#!/usr/bin/env python3
"""Run Perch's UI tests: each test file under tests/ui/scenarios/ drives the real app (from source,
in demo mode: no X account, no network) with real mouse and keyboard input, on a private Xvfb
display and D-Bus session, with its own config and cache folders.

    tests/ui/run.py                 every test
    tests/ui/run.py narrow motion   just these (file names without .py)

Needs: Xvfb, xdotool, dbus-run-session, Python with GTK 4 / libadwaita / GStreamer / libspelling /
GtkSourceView / libsecret bindings, Node.js, and the sidecar built (cd sidecar && npm run build).
Screenshots go to tests/ui/out/. Exit status: 0 when every check passed.
"""

import ast
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SCENARIOS = HERE / "scenarios"
OUT = HERE / "out"
TIMEOUT = 300  # seconds per run


def settings_of(path: Path) -> tuple[list[dict], int]:
    """A test's RUNS (environments to run it in) and STARTS (1, or 2 for tests across a restart)."""
    runs, starts = [{}], 1
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id == "RUNS":
                runs = ast.literal_eval(node.value)
            elif node.targets[0].id == "STARTS":
                starts = int(ast.literal_eval(node.value))
    return runs, starts


def free_display() -> int:
    for number in range(90, 140):
        if not Path(f"/tmp/.X11-unix/X{number}").exists() and not Path(f"/tmp/.X{number}-lock").exists():
            return number
    raise SystemExit("no free X display number")


def run_once(test: Path, extra_env: dict, start: int, home: Path) -> tuple[int, int, list[str], str]:
    """One start of one test: (passed, total, failed check lines, output)."""
    display = free_display()
    xvfb = subprocess.Popen(["Xvfb", f":{display}", "-screen", "0", "1100x1000x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            if Path(f"/tmp/.X11-unix/X{display}").exists():
                break
            time.sleep(0.1)
        env = {
            **os.environ,
            "DISPLAY": f":{display}",
            "GDK_BACKEND": "x11",
            "GSK_RENDERER": "cairo",
            "PERCH_DEMO": "1",
            "XDG_CONFIG_HOME": str(home / "config"),
            "XDG_CACHE_HOME": str(home / "cache"),
            "XDG_DATA_HOME": str(home / "data"),
            "PERCH_TEST_START": str(start),
            "NO_AT_BRIDGE": "1",
            "GDK_DEBUG": "no-portals",  # (no desktop settings: the same fonts and look on every machine)
            **{k: str(v) for k, v in extra_env.items()},
        }
        env.pop("WAYLAND_DISPLAY", None)
        try:
            result = subprocess.run(
                ["dbus-run-session", "--", sys.executable, str(HERE / "harness.py"), str(test), str(OUT)],
                cwd=REPO,
                env=env,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=TIMEOUT,
            )
            output = result.stdout + result.stderr
        except subprocess.TimeoutExpired as err:
            output = f"{err.stdout or ''}{err.stderr or ''}\nTIMED OUT after {TIMEOUT}s"
    finally:
        xvfb.terminate()
        xvfb.wait(timeout=10)
    lines = output.splitlines()
    passed = sum(1 for line in lines if line.startswith("PASS "))
    failed = [line for line in lines if line.startswith("FAIL ")]
    if not any(line.endswith("checks passed") for line in lines):
        failed.append("FAIL the test didn't finish")
    return passed, passed + len(failed), failed, output


def main(names: list[str]) -> int:
    if not (REPO / "sidecar" / "dist" / "sidecar.cjs").exists():
        raise SystemExit("Build the sidecar first: cd sidecar && npm ci && npm run build")
    tests = sorted(SCENARIOS.glob("*.py"))
    if names:
        tests = [t for t in tests if t.stem in names]
        if missing := set(names) - {t.stem for t in tests}:
            raise SystemExit(f"no such test: {', '.join(sorted(missing))}")
    OUT.mkdir(exist_ok=True)
    all_ok = True
    total_passed = total_checks = 0
    for test in tests:
        runs, starts = settings_of(test)
        for extra_env in runs:
            label = test.stem + (f" {extra_env}" if extra_env else "")
            home = Path(tempfile.mkdtemp(prefix="perch-ui-"))
            try:
                for start in range(1, starts + 1):
                    began = time.monotonic()
                    passed, total, failed, output = run_once(test, extra_env, start, home)
                    # The whole log of each run, next to the screenshots.
                    log_name = test.stem + "".join(f"-{k}" for k in extra_env if k != "PERCH_DEMO_GROWING") + (f"-start{start}" if starts > 1 else "")
                    (OUT / f"{log_name}.log").write_text(output)
                    total_passed += passed
                    total_checks += total
                    which = f" (start {start})" if starts > 1 else ""
                    status = "ok" if not failed else "FAILED"
                    print(f"{status:6} {label}{which}: {passed}/{total} checks, {time.monotonic() - began:.0f}s", flush=True)
                    for line in failed:
                        print(f"         {line}")
                    if failed:
                        all_ok = False
                        if os.environ.get("PERCH_TEST_VERBOSE") or "didn't finish" in failed[-1]:
                            print("\n".join("         | " + line for line in output.splitlines()[-40:]))
            finally:
                shutil.rmtree(home, ignore_errors=True)
    print(f"\n{'All' if all_ok else 'Not all'} checks passed: {total_passed}/{total_checks}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

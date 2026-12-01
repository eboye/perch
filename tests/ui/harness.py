"""Drive Perch (from source, in demo mode) through one UI test with real X input.

Run by tests/ui/run.py, inside a private Xvfb display and D-Bus session:

    python3 harness.py <test file> <screenshot dir>

A test file defines ``scenario(app)``: a generator that does things to the app and yields how many
seconds to wait before going on. It can set ``ENV = {...}`` (environment for Perch and its sidecar,
applied before they start), ``RUNS = [{...}, ...]`` (run it once per environment) and ``STARTS = 2``
(run it twice on the same config and cache: ``start()`` says which time it is).

Helpers a test can use (they're in its globals):
  check(name, ok, detail)   a result line: PASS / FAIL
  find_all(root, pred)      every widget under root that pred() accepts
  mapped(widget)            on screen?
  click(widget, fx, fy)     a real mouse click (xdotool) at a point of the widget (fractions)
  key(*keys) / type_text(s) real key presses / typing
  shot(name, widget=None)   a screenshot (PNG) of the window or a widget
  until(condition, timeout) wait for something to happen (yield from until(...))
  record(widget, seconds)   one frame per frame-clock tick: .frames = [(t, texture)]
  region_bytes / region_stats / bounds_in   pixels and positions, to measure animations
  visible_page(window)      the page on top
  launched                  links that would have gone to the browser (nothing is ever opened)
  start()                   1 or 2, for STARTS = 2
"""

import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
scenario_path, out_dir = sys.argv[1], sys.argv[2]
sys.path.insert(0, str(REPO))
os.makedirs(out_dir, exist_ok=True)

# The test's ENV goes in before Perch (and the sidecar it starts) reads its environment.
_namespace: dict = {}
with open(scenario_path) as _source:
    _code = compile(_source.read(), scenario_path, "exec")

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gst", "1.0")
from gi.repository import Adw, Gdk, GLib, Graphene, Gst, Gtk  # noqa: E402,F401

results: list[tuple[bool, str]] = []
launched: list[str] = []  # links Perch would have opened in the browser


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((bool(ok), name))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}".rstrip(), flush=True)


def start() -> int:
    return int(os.environ.get("PERCH_TEST_START") or 1)


def find_all(root, pred):
    found = []
    stack = [root]
    while stack:
        widget = stack.pop()
        if pred(widget):
            found.append(widget)
        child = widget.get_last_child()
        while child is not None:
            stack.append(child)
            child = child.get_prev_sibling()
    return found


def mapped(widget) -> bool:
    return widget.get_mapped()


def _window_origin(window) -> tuple[int, int]:
    """Where the window's surface is on the X screen."""
    title = window.get_title() or "Perch"
    out = subprocess.run(["xdotool", "search", "--name", f"^{title}$", "getwindowgeometry"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if "Position:" in line:
            x, y = line.split("Position:")[1].split("(")[0].strip().split(",")
            return int(x), int(y)
    return 0, 0


def click(widget, fx: float = 0.5, fy: float = 0.5) -> None:
    """A real mouse click (xdotool) at a point of ``widget`` (fractions of its width and height)."""
    window = widget.get_root()
    ok, bounds = widget.compute_bounds(window)
    assert ok, "the widget isn't in the window"
    surface_x, surface_y = window.get_surface_transform()
    origin_x, origin_y = _window_origin(window)
    x = origin_x + surface_x + bounds.get_x() + bounds.get_width() * fx
    y = origin_y + surface_y + bounds.get_y() + bounds.get_height() * fy
    subprocess.run(["xdotool", "mousemove", "--sync", str(int(x)), str(int(y)), "click", "1"], check=False)


def until(condition, timeout: float = 5.0, step: float = 0.1):
    """Wait (``yield from until(...)``) until ``condition()`` is true, or ``timeout`` seconds — so
    a test doesn't depend on how fast the machine is. Then a short pause for the screen to settle."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if condition():
                break
        except Exception:  # (not there yet)
            pass
        yield step
    yield 0.2


def key(*keys: str) -> None:
    subprocess.run(["xdotool", "key", *keys], check=False)


def type_text(text: str) -> None:
    subprocess.run(["xdotool", "type", "--delay", "20", text], check=False)


def _render(widget):
    paintable = Gtk.WidgetPaintable(widget=widget)
    snapshot = Gtk.Snapshot()
    paintable.snapshot(snapshot, widget.get_width(), widget.get_height())
    node = snapshot.to_node()
    if node is None:  # (nothing drawn yet)
        return None
    return widget.get_native().get_renderer().render_texture(node, None)


def shot(name: str, widget=None) -> str | None:
    texture = _render(widget or Gtk.Application.get_default()._window())
    if texture is None:
        return None
    path = os.path.join(out_dir, f"{name}.png")
    texture.save_to_png(path)
    return path


class Recording:
    """Frames of a widget, one per frame-clock tick: [(seconds since start, texture)]."""

    def __init__(self, widget, seconds: float):
        self.frames: list = []
        self._widget = widget
        self._start = time.monotonic()
        self._end = self._start + seconds
        widget.add_tick_callback(self._tick)

    def _tick(self, _widget, _clock) -> bool:
        now = time.monotonic()
        texture = _render(self._widget)
        if texture is not None:
            self.frames.append((now - self._start, texture))
        return now < self._end


def record(widget, seconds: float) -> Recording:
    return Recording(widget, seconds)


def _pixels(texture):
    downloader = Gdk.TextureDownloader.new(texture)
    downloader.set_format(Gdk.MemoryFormat.R8G8B8A8)
    data, stride = downloader.download_bytes()
    return data.get_data(), stride


def region_stats(texture, x: int, y: int, w: int, h: int, test) -> tuple[int, float]:
    """Within a rectangle: how many pixels pass ``test(r, g, b, a)``, and the mean brightness."""
    raw, stride = _pixels(texture)
    width, height = texture.get_width(), texture.get_height()
    count, total, n = 0, 0.0, 0
    for row in range(max(0, y), min(height, y + h)):
        base = row * stride
        for col in range(max(0, x), min(width, x + w)):
            i = base + col * 4
            r, g, b, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
            if test(r, g, b, a):
                count += 1
            total += (r + g + b) / 3
            n += 1
    return count, (total / n if n else 0.0)


def region_bytes(texture, x: int, y: int, w: int, h: int) -> bytes:
    """The raw pixels of a rectangle (to tell frames apart)."""
    raw, stride = _pixels(texture)
    x0, x1 = max(0, x), min(texture.get_width(), x + w)
    return b"".join(raw[row * stride + x0 * 4 : row * stride + x1 * 4] for row in range(max(0, y), min(texture.get_height(), y + h)))


def bounds_in(widget, ancestor) -> tuple[int, int, int, int]:
    ok, rect = widget.compute_bounds(ancestor)
    assert ok
    return int(rect.get_x()), int(rect.get_y()), int(rect.get_width()), int(rect.get_height())


def visible_page(window):
    return window._nav.get_visible_page()


class _FakeLauncher:
    """Stands in for Gtk.UriLauncher: records the link instead of opening a browser."""

    def __init__(self, uri=None, **_kwargs):
        self.uri = uri

    def launch(self, *_args):
        launched.append(self.uri)


def main() -> int:
    namespace = dict(globals())
    exec(_code, namespace)
    for name, value in (namespace.get("ENV") or {}).items():
        os.environ[name] = str(value)

    from perch.main import PerchApplication
    from perch.window import PerchWindow

    # GNOME's default font, whatever this machine has set (sizes are measured; they should match).
    Gtk.Settings.get_default().set_property("gtk-font-name", "Adwaita Sans 11")
    Gtk.UriLauncher = _FakeLauncher
    # Links in text that Perch doesn't open itself, GTK would hand to the browser: record those
    # instead (and say they were handled, so nothing is launched).
    original_open_link = PerchWindow.open_link

    def open_link(self, uri):
        if not original_open_link(self, uri):
            launched.append(uri)
        return True

    PerchWindow.open_link = open_link

    app = PerchApplication()
    state = {"steps": None, "began": time.monotonic()}

    def finish() -> None:
        passed = sum(1 for ok, _ in results if ok)
        print(f"{passed}/{len(results)} checks passed", flush=True)
        app._quit()

    def ready() -> bool:
        """Signed in (demo) with the first timeline loaded, or 20 s gone by."""
        window = app._main_window
        views = getattr(window, "_views", {}) if window is not None else {}
        following = views.get("following")
        loaded = following is not None and following.list_box.get_row_at_index(0) is not None
        return loaded or time.monotonic() - state["began"] > 20

    def step() -> bool:
        try:
            if state["steps"] is None:
                if not ready():
                    GLib.timeout_add(100, step)
                    return GLib.SOURCE_REMOVE
                state["steps"] = namespace["scenario"](app)
            delay = next(state["steps"])
        except StopIteration:
            finish()
            return GLib.SOURCE_REMOVE
        except Exception:
            traceback.print_exc()
            check("the test ran to the end (it crashed)", False)
            finish()
            return GLib.SOURCE_REMOVE
        GLib.timeout_add(int(delay * 1000), step)
        return GLib.SOURCE_REMOVE

    app.connect("activate", lambda *_: GLib.timeout_add(500, step))
    Gst.init(None)
    app.run([sys.argv[0]])
    return 0 if results and all(ok for ok, _ in results) else 1


sys.exit(main())

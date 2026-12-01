"""Every tab is saved for the next start: on the second start, Notifications and Messages show their
saved rows at once (before X answers) and swap in the fresh ones without a spinner; news that comes
while a tab is hidden or on screen refreshes it in place."""

STARTS = 2  # the first start loads the tabs and quits; the second checks what it opens on


def scenario(app):
    from perch.messages import ConversationRow
    from perch.notifications import NotificationRow

    window = app._window()
    yield 3.0

    def tab_button(title):
        return next(b for b in find_all(window, lambda w: isinstance(w, Gtk.ToggleButton) and mapped(w)) if any(isinstance(l, Gtk.Label) and l.get_text() == title for l in find_all(b, lambda w: True)))

    def rows(view):
        out, i = [], 0
        while (row := view.list_box.get_row_at_index(i)) is not None:
            out.append(row)
            i += 1
        return out

    def texts(row):
        return [w.get_text() for w in find_all(row, lambda w: isinstance(w, Gtk.Label)) if w.get_text()]

    if start() == 1:
        for title, name in (("For You", "foryou"), ("Notifications", "notifications"), ("Messages", "messages"), ("Following", "following")):
            click(tab_button(title))
            yield from until(lambda name=name: window._stack.get_visible_child_name() == name and window._views[name].list_box.get_row_at_index(0) is not None, 8)
        for name in ("following", "foryou", "notifications", "messages"):
            check(f"first start: {name} loaded", window._views[name].list_box.get_row_at_index(0) is not None)
        yield 2.0  # (a tab is saved a moment after it changes)
        window._save_timelines_now()
        folder = os.path.join(os.environ["XDG_CACHE_HOME"], "perch", "snapshots")
        files = {f for _root, _dirs, names in os.walk(folder) for f in names}
        check("first start: every tab was saved", {"following.json", "foryou.json", "notifications.json", "messages.json"} <= files, str(sorted(files)))
        return

    calls = []
    original_call = window.sidecar.call

    def spy(method, params, callback, *args, **kwargs):
        calls.append(method)
        return original_call(method, params, callback, *args, **kwargs)

    window.sidecar.call = spy

    for name, kind in (("notifications", NotificationRow), ("messages", ConversationRow)):
        view = window._views[name]
        check(f"{name}: not loaded before it's opened", not view.loaded_once)
        before = len(calls)
        window.show_tab(name)
        # Looked at straight away: nothing can have come back from X (the sidecar) yet.
        shown = rows(view)
        footer = view._footer.get_visible_child_name()
        check(f"{name}: its saved rows show at once", len(shown) >= 3 and all(isinstance(r, kind) for r in shown), f"rows={len(shown)}")
        check(f"{name}: no spinner", footer != "loading" and view.get_visible_child_name() == "list", f"footer={footer}")
        saved_text = [texts(r)[:2] for r in shown[:4]]
        yield from until(lambda view=view, shown=shown: rows(view) and rows(view)[0] is not shown[0], 8)
        fresh = rows(view)
        check(f"{name}: then asks X for the fresh list", any(m in ("notifications", "dm.inbox") for m in calls[before:]), str(calls[before:]))
        check(f"{name}: the fresh rows replace the saved ones", bool(fresh) and fresh[0] is not shown[0])
        check(f"{name}: the saved copy shows the same names and text", saved_text == [texts(r)[:2] for r in fresh[:4]])

    window.show_tab("foryou")
    check("For You: saved rows show at once", len(rows(window._views["foryou"])) >= 3)
    yield 1.5

    # News while the tab is hidden: it refreshes in place when shown (rows stay meanwhile).
    notifications = window._views["notifications"]
    window.show_tab("following")
    yield 1.0
    window.on_notifications_polled(1, True)
    check("hidden tab with news: marked to refresh, rows kept", notifications.stale and len(rows(notifications)) >= 3)
    before = len(calls)
    old_first = rows(notifications)[0]
    click(tab_button("Notifications"))
    yield 0.05
    check("… shown again: the old rows stay until the new ones come", len(rows(notifications)) >= 3 and notifications._footer.get_visible_child_name() != "loading")
    yield from until(lambda: rows(notifications)[0] is not old_first, 8)
    check("… then it refreshes in place", not notifications.stale and rows(notifications)[0] is not old_first and "notifications" in calls[before:])

    # News while it's on screen: swapped in where you are.
    old_first = rows(notifications)[0]
    window.on_notifications_polled(0, True)
    check("tab on screen with news: rows stay meanwhile", len(rows(notifications)) >= 3)
    yield from until(lambda: rows(notifications)[0] is not old_first, 8)
    check("… then the fresh list is in", rows(notifications)[0] is not old_first)

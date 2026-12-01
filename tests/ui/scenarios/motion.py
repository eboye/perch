"""Perch's animations, measured frame by frame; and with "Reduce animation" on, that nothing moves.

An animation shows up as frames that differ from both the first and the last (in-between frames),
or as a value (the heart's size, the new posts' tint, a picture's brightness) changing over frames.
"""

# Once as usual, once with the desktop's "Reduce animation" (gtk-enable-animations off).
RUNS = [{"PERCH_DEMO_GROWING": "1"}, {"PERCH_DEMO_GROWING": "1", "PERCH_TEST_REDUCED": "1"}]


def scenario(app):
    import base64

    from perch import motion
    from perch.tweet_row import TweetRow

    window = app._window()
    yield 3.0
    following = window._views["following"]
    settings = Gtk.Settings.get_default()
    if os.environ.get("PERCH_TEST_REDUCED") == "1":
        settings.set_property("gtk-enable-animations", False)
    reduced = not settings.get_property("gtk-enable-animations")
    label = " (reduced motion)" if reduced else ""

    def in_between(rec, rect):
        """How many recorded frames differ from both the first and the last."""
        frames = [region_bytes(tex, *rect) for _t, tex in rec.frames]
        if len(frames) < 3:
            return 0, len(frames)
        first, last = frames[0], frames[-1]
        return sum(1 for f in frames[1:-1] if f != first and f != last), len(frames)

    def red(r, g, b, a):
        return a > 100 and r > 150 and g < 100 and b < 100

    def bluish(r, g, b, a):
        return a > 100 and b - r > 18 and b > 120

    def moves(name, rec, rect, allowed_when_reduced=0):
        middle, total = in_between(rec, rect)
        if reduced:
            check(f"{name}: at once{label}", middle <= allowed_when_reduced, f"in-between frames={middle}/{total}")
        else:
            check(f"{name}: animates", middle >= 2, f"in-between frames={middle}/{total}")

    # Like: the heart pops (grows, then settles).
    row = next(r for r in [following.list_box.get_row_at_index(i) for i in range(6)] if isinstance(r, TweetRow) and not r.tweet.get("liked"))
    like = row.actions._like
    following.scroll_to_row(row)
    yield 0.8
    bx, by, bw, bh = bounds_in(like, window)
    rect = (bx - 8, by - 8, bw + 16, bh + 16)
    rec = record(window, 0.9)
    click(like)
    yield 1.4
    yield from until(lambda: like.has_css_class("liked"))
    counts = [region_stats(tex, *rect, red)[0] for _t, tex in rec.frames]
    final, peak = counts[-1], max(counts)
    if reduced:
        check("like: no pop" + label, peak <= final * 1.05 + 2, f"peak={peak} final={final}")
    else:
        check("like: the heart grows, then settles", final > 20 and peak >= final * 1.3, f"peak={peak} final={final} frames={len(counts)}")
    check("like: it ends liked" + label, final > 20 and like.has_css_class("liked"))

    # Tabs cross-fade.
    window.show_tab("foryou")  # (loaded once, so both lists are ready)
    yield 2.0
    window.show_tab("following")
    yield 1.0
    tab_button = next(b for b in find_all(window, lambda w: isinstance(w, Gtk.ToggleButton) and mapped(w)) if any(isinstance(l, Gtk.Label) and l.get_text() == "For You" for l in find_all(b, lambda w: True)))
    cx, cy, cw, ch = bounds_in(window._stack, window)
    rec = record(window, 0.8)
    click(tab_button)
    yield 1.2
    moves("tabs: cross-fade", rec, (cx, cy + 40, cw, min(ch - 80, 500)))
    window.show_tab("following")
    yield 1.0

    # The new-posts pill drops in; the posts it brings fade in, tinted for a moment.
    following.scroll_to_top()
    yield 0.5
    following._new_posts.set_visible(False)
    rec = record(window, 2.0)
    window.sidecar.fresh(window.sidecar.call, "timeline", {"kind": "following"}, lambda result, error: window.on_timeline_polled("following", (result or {}).get("list") or []))
    yield 2.3
    pill = following._new_posts
    check("the poll offered new posts" + label, pill.get_visible())
    px, py, pw, ph = bounds_in(pill, window)
    moves("new-posts pill: slides in", rec, (px, py - 30, pw, ph + 30))
    shot("motion-pill" + ("-reduced" if reduced else ""))
    first_before = following.list_box.get_row_at_index(0)
    rec = record(window, 2.4)
    click(pill)
    yield 2.8
    top = following.list_box.get_row_at_index(0)
    check("new posts came in on top" + label, top is not first_before and isinstance(top, TweetRow))
    tx, ty, tw, th = bounds_in(top, window)
    top_y = max(ty + 4, py + ph + 6)  # (below where the pill was: it stays a moment, and it's blue)
    tints = [region_stats(tex, tx + 4, top_y, tw - 8, max(10, min(ty + th - 4 - top_y, 60)), bluish)[0] for _t, tex in rec.frames]
    if reduced:
        check("new posts: no tint" + label, max(tints) <= tints[-1] + 50, f"peak={max(tints)} end={tints[-1]}")
    else:
        check("new posts: tinted, then the tint fades", max(tints) > 2000 and tints[-1] < max(tints) * 0.2, f"peak={max(tints)} end={tints[-1]}")

    # Pictures that had to be downloaded fade in; ones already in memory just appear.
    picture = Gtk.Picture(width_request=80, height_request=80, can_shrink=True, content_fit=Gtk.ContentFit.COVER)
    holder = Gtk.Box(halign=Gtk.Align.END, valign=Gtk.Align.END, margin_end=20, margin_bottom=20)
    holder.append(picture)
    overlay = following._new_posts.get_parent()  # (the overlay over the list)
    overlay.add_overlay(holder)
    yield 0.5
    pixels = GLib.Bytes.new(bytes([221 if reduced else 220, 30, 30, 255]) * 64)  # (a picture not in memory yet)
    png = Gdk.MemoryTexture.new(8, 8, Gdk.MemoryFormat.R8G8B8A8, pixels, 32).save_to_png_bytes().get_data()
    url = "data:image/png;base64," + base64.b64encode(png).decode()
    rec = record(window, 0.8)
    motion.load_picture(url, picture)
    yield 1.0
    rect = bounds_in(picture, window)
    brightness = [round(region_stats(tex, *rect, red)[1]) for _t, tex in rec.frames]
    if reduced:
        check("picture: appears at once" + label, len(set(brightness)) <= 2, str(brightness))
    else:
        check("picture (downloaded): fades in", len(set(brightness)) >= 4, str(brightness))
    picture.set_paintable(None)
    yield 0.3
    rec = record(window, 0.6)
    motion.load_picture(url, picture)
    yield 0.8
    brightness = [round(region_stats(tex, *rect, red)[1]) for _t, tex in rec.frames]
    check("picture (in memory): just appears" + label, len(set(brightness)) <= 2, str(brightness))
    overlay.remove_overlay(holder)

    # Notification filters fade the list in.
    window.show_tab("notifications")
    yield 2.0
    notifications = window._views["notifications"]
    likes_button = next(b for b in find_all(notifications, lambda w: isinstance(w, Gtk.ToggleButton) and mapped(w)) if b.get_tooltip_text() == "Likes")
    lx, ly, lw, lh = bounds_in(notifications.list_box, window)
    rec = record(window, 0.6)
    click(likes_button)
    yield 1.0
    check("filter: switched to Likes" + label, notifications.mode == "likes")
    moves("filter: the list fades in", rec, (lx, ly, lw, min(lh, 300)))

    # Messages: a sent message slides up.
    window.show_tab("messages")
    yield 2.0
    click(window._views["messages"].list_box.get_row_at_index(0), 0.5, 0.5)
    yield from until(lambda: visible_page(window).get_tag() != "home", 8)
    yield 1.0
    page = visible_page(window)
    entry = next((w for w in find_all(page, lambda w: isinstance(w, (Gtk.Text, Gtk.TextView)) and mapped(w))), None)
    check("a conversation opened" + label, entry is not None, type(page).__name__)
    click(entry)
    yield from until(lambda: entry.has_focus())
    type_text("motion check")

    def typed():
        buffer = entry.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False) if isinstance(entry, Gtk.TextView) else buffer.get_text()
        return text == "motion check"

    yield from until(typed)
    bubbles = next(w for w in find_all(page, lambda w: isinstance(w, Gtk.ListBox) and w.has_css_class("bubble-list")))
    count = 0
    while bubbles.get_row_at_index(count):
        count += 1
    # The new message's place in the list, every frame: the slide moves it (a CSS transform is part
    # of where GTK puts a widget), and scrolling the conversation doesn't (it's relative to the list).
    places = []

    def follow(_widget, _clock):
        row = bubbles.get_row_at_index(count)
        if row is not None and row.get_mapped():
            ok, rect = row.compute_bounds(bubbles)
            if ok and rect.get_y() >= 0:  # (not before it's been laid out)
                places.append(round(rect.get_y(), 1))
        return len(places) < 60

    window.add_tick_callback(follow)
    key("Return")
    yield from until(lambda: bubbles.get_row_at_index(count) is not None)
    yield 1.5
    check("the message was added" + label, bubbles.get_row_at_index(count) is not None)
    distinct = len(set(places))
    if reduced:
        check(f"message: appears at once{label}", distinct <= 1, f"places={sorted(set(places))}")
    else:
        check("message: slides up", distinct >= 3 and places[0] > places[-1], f"from {places[:1]} to {places[-1:]} through {distinct} places")
    window._nav.pop_to_tag("home")
    yield 1.0

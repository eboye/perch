"""At phone width (360px) every tab and page fits — nothing needs more width than the window has —
the buttons under posts work with the mouse, the notification filters are icons (none cut short),
and widening the window brings the normal layout back."""


def scenario(app):
    from perch.tweet_row import TweetRow

    window = app._window()
    yield 3.0
    following = window._views["following"]

    def fits(title):
        yield 1.5
        need = window.get_content().measure(Gtk.Orientation.HORIZONTAL, -1)[0]
        check(f"360px: {title} fits", need <= window.get_width() <= 362, f"needs {need}px, window {window.get_width()}px")

    window.set_default_size(360, 760)
    yield 2.0
    check("360px: the compact style is on, the tabs are at the bottom", window.has_css_class("compact") and window._title_stack.get_visible_child_name() == "none")
    for tab in ("following", "foryou", "notifications", "messages"):
        window.show_tab(tab)
        yield from fits(tab)
        shot(f"narrow-{tab}")

    notifications = window._views["notifications"]
    window.show_tab("notifications")
    yield 1.0
    group = next(w for w in find_all(notifications, lambda w: isinstance(w, Adw.ToggleGroup)))
    cut =[label.get_text() for label in find_all(group, lambda w: isinstance(w, Gtk.Label) and mapped(w)) if label.get_layout().is_ellipsized()]
    check("360px: no notification filter is cut short", not cut, str(cut))
    likes = next(b for b in find_all(group, lambda w: isinstance(w, Gtk.ToggleButton) and mapped(w)) if b.get_tooltip_text() == "Likes")
    click(likes)
    yield from until(lambda: notifications.mode == "likes")
    check("… the Likes icon filters to likes", notifications.mode == "likes")

    window.show_tab("following")
    yield 1.0
    window.open_profile("mirachen")
    yield from fits("a profile")
    shot("narrow-profile")
    window._nav.pop_to_tag("home")
    yield 1.0
    following.list_box.get_row_at_index(1).activate_post()
    yield from fits("a post page")
    window._nav.pop_to_tag("home")
    yield 1.0
    window.open_lists()
    yield from fits("lists")
    window._nav.pop_to_tag("home")
    yield 1.0

    # The buttons under a post, with the mouse.
    row = next(r for r in [following.list_box.get_row_at_index(i) for i in range(6)] if isinstance(r, TweetRow) and not r.tweet.get("liked"))
    following.scroll_to_row(row)
    yield 0.8
    like, bookmark = row.actions._like, row.actions._bookmark
    _ok, like_box = like.compute_bounds(window)
    _ok, book_box = bookmark.compute_bounds(window)
    check("360px: a post's buttons are inside the window, not overlapping", book_box.get_x() + book_box.get_width() <= window.get_width() and like_box.get_x() + like_box.get_width() <= book_box.get_x())
    click(like)
    yield from until(lambda: like.has_css_class("liked"))
    check("… Like works with the mouse", like.has_css_class("liked"))
    click(bookmark)
    yield from until(lambda: bookmark.has_css_class("bookmarked"))
    check("… Bookmark works with the mouse", bookmark.has_css_class("bookmarked"))

    # Wide again.
    window.set_default_size(900, 760)
    yield 2.0
    check("wide: normal style, tabs in the header", not window.has_css_class("compact") and window._title_stack.get_visible_child_name() == "switcher")
    window.show_tab("notifications")
    yield 1.0
    labels = [label.get_text() for label in find_all(group, lambda w: isinstance(w, Gtk.Label) and mapped(w))]
    check("wide: the filters are words again", labels == ["All", "Mentions", "Likes", "Reposts", "Follows", "Notes"], str(labels))
    window.show_tab("following")
    yield 1.0
    xs = []
    for i in range(4):
        r = following.list_box.get_row_at_index(i)
        if isinstance(r, TweetRow):
            _ok, b = r.actions._like.compute_bounds(r)
            xs.append(round(b.get_x()))
    check("wide: the Like buttons line up from post to post", len(set(xs)) == 1, str(xs))

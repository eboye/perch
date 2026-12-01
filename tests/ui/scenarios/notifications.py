"""Notifications open inside Perch (posts, profiles, Spaces); Community Notes requests open their
post and offer Rate on X; the filters (Likes, Notes, …) filter; follows next to each other are one
row that opens your Followers."""


def scenario(app):
    from perch.notifications import NotificationRow, group_notifications
    from perch.people import PeoplePage
    from perch.profile import ProfilePage
    from perch.tweet_detail import TweetDetailPage

    window = app._window()
    yield 3.0
    opened_spaces = []
    window.open_space = lambda space_id: opened_spaces.append(space_id)
    window.show_tab("notifications")
    yield 2.5
    view = window._views["notifications"]
    group = next(w for w in find_all(view, lambda w: isinstance(w, Adw.ToggleGroup)))

    def rows():
        return [r for r in view.visible_rows() if isinstance(r, NotificationRow)]

    def row_with(text):
        return next((r for r in rows() if any(text in (w.get_text() or "") for w in find_all(r, lambda w: isinstance(w, Gtk.Label)))), None)

    def texts(row):
        return [w.get_text() for w in find_all(row, lambda w: isinstance(w, Gtk.Label) and mapped(w))]

    def open_row(row, fy=0.15):
        view.scroll_to_row(row)
        yield 0.5
        click(row, 0.97, fy)
        yield from until(lambda: visible_page(window).get_tag() != "home" or opened_spaces, 8)
        yield 0.5

    # A like opens the post; a Space opens the Space.
    yield from open_row(row_with("liked your post"))
    check("a like opens the post in Perch", isinstance(visible_page(window), TweetDetailPage))
    window._nav.pop_to_tag("home")
    yield 1.0
    yield from open_row(row_with("hosting a Space"))
    check("a Space notification opens the Space", opened_spaces == ["1demoSpace"])

    # Community Notes asking for help: its post in Perch, and Rate on X.
    note_row = next(r for r in rows() if r.icon == "birdwatch_icon")
    check("Community Notes request: shows the post it's about", any(t.startswith("Reading through the Flatpak docs") for t in texts(note_row)), str(texts(note_row)))
    rate = next(w for w in find_all(note_row, lambda w: isinstance(w, Gtk.Button) and w.get_label() == "Rate on X"))
    check("… has its own icon and a Rate on X button", rate is not None and [i.get_icon_name() for i in find_all(note_row, lambda w: isinstance(w, Gtk.Image) and w.has_css_class("notification-icon"))] == ["emoji-people-symbolic"])
    yield from open_row(note_row)
    page = visible_page(window)
    check("… clicking it opens the post in Perch", isinstance(page, TweetDetailPage) and page.tweet_id == "900014", getattr(page, "tweet_id", type(page).__name__))
    window._nav.pop_to_tag("home")
    yield 1.0
    view.scroll_to_row(note_row)
    yield 0.5
    click(rate)
    yield from until(lambda: launched)
    check("… Rate on X opens the note on X (and only that)", launched == ["https://twitter.com/i/birdwatch/n/1demoNote?src=ntab"] and visible_page(window).get_tag() == "home", str(launched))

    # Filters, with the mouse.
    def choose(tooltip, mode):
        view.scroll_to_top()
        yield 0.3
        button = next(b for b in find_all(group, lambda w: isinstance(w, Gtk.ToggleButton) and mapped(w)) if b.get_tooltip_text() == tooltip)
        click(button)
        yield from until(lambda: view.mode == mode)

    yield from choose("Notes", "notes")
    check("the Notes filter shows only Community Notes", view.mode == "notes" and [r.icon for r in rows()] == ["birdwatch_icon"], str([r.icon for r in rows()]))
    yield from choose("Likes", "likes")
    check("the Likes filter shows only likes", rows() and all(r.icon == "heart_icon" for r in rows()))
    yield from choose("All", "all")
    check("All shows everything again", len(rows()) >= 5)

    # Follows next to each other: one row, which opens your Followers; avatars open profiles.
    follows = [r for r in rows() if r.icon == "person_icon"]
    check("two follows in a row are one notification", len(follows) == 1 and any("Sam Okafor and Linus Ortega followed you" == t for t in texts(follows[0])), str([texts(r) for r in follows]))
    avatars = find_all(follows[0], lambda w: isinstance(w, Adw.Avatar))
    check("… with both avatars", len(avatars) == 2)
    yield from open_row(follows[0], 0.5)
    page = visible_page(window)
    check("… clicking it opens your Followers", isinstance(page, PeoplePage) and page.get_tag().startswith("followers-"), f"{type(page).__name__} {page.get_tag()}")
    window._nav.pop_to_tag("home")
    yield 1.0
    view.scroll_to_row(follows[0])
    yield 0.5
    click(avatars[1])
    yield from until(lambda: visible_page(window).get_tag() != "home", 8)
    yield 0.5
    page = visible_page(window)
    check("… an avatar opens that person's profile", isinstance(page, ProfilePage) and page.handle == "lortega")
    window._nav.pop_to_tag("home")
    yield 0.8

    # The grouping rules themselves.
    users = {"1": {"id": "1", "fullName": "A"}, "2": {"id": "2", "fullName": "B"}, "3": {"id": "3", "fullName": "C"}}
    items = [
        {"id": "a", "icon": "person_icon", "message": "A followed you", "from": ["1"], "receivedAt": "3"},
        {"id": "b", "icon": "heart_icon", "message": "B liked your post", "from": ["2"], "target": ["9"], "receivedAt": "2"},
        {"id": "c", "icon": "person_icon", "message": "B followed you", "from": ["2"], "receivedAt": "1"},
        {"id": "d", "icon": "person_icon", "message": "C and 2 others followed you", "from": ["3"], "receivedAt": "0"},
    ]
    merged = group_notifications(items, users)
    check("grouping: follows apart stay apart; neighbours merge, with X's 'and N others'", [m.get("message") for m in merged] == ["A followed you", "B liked your post", "B, C and 2 others followed you"], str([m.get("message") for m in merged]))
    check("grouping: a lone follow opens the profile, a group your Followers", not merged[0].get("followGroup") and merged[2].get("followGroup"))

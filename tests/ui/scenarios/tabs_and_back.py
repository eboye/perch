"""The basics with the mouse: switching tabs, opening a post and going back, liking, the new-posts
pill — including doing them quickly, while animations are still running."""

ENV = {"PERCH_DEMO_GROWING": "1"}  # every fresh first page has 2 new posts on top


def scenario(app):
    from perch.tweet_detail import TweetDetailPage
    from perch.tweet_row import TweetRow

    window = app._window()
    yield 3.0
    following = window._views["following"]
    check("the timeline loaded", isinstance(following.list_box.get_row_at_index(0), TweetRow))

    def tab_button(title):
        return next(b for b in find_all(window, lambda w: isinstance(w, Gtk.ToggleButton) and mapped(w)) if any(isinstance(l, Gtk.Label) and l.get_text() == title for l in find_all(b, lambda w: True)))

    for title, name in (("For You", "foryou"), ("Notifications", "notifications"), ("Messages", "messages"), ("Following", "following")):
        click(tab_button(title))
        yield 1.5
        check(f"clicking the {title} tab shows it", window._stack.get_visible_child_name() == name and window._views[name].list_box.get_row_at_index(0) is not None)

    # Hop between tabs faster than the cross-fade.
    for name in ("foryou", "notifications", "messages", "following", "foryou", "following"):
        window.show_tab(name)
        yield 0.08
    yield 1.5
    check("hopping between tabs ends on the last one", window._stack.get_visible_child_name() == "following")

    # Like, five quick clicks while the pop animation runs.
    row = following.list_box.get_row_at_index(0)
    like = row.actions._like
    was = bool(row.tweet.get("liked"))
    for _ in range(5):
        click(like)
        yield 0.12
    yield 1.5
    # (Clicks while a like is being sent are ignored, so how many count depends on timing.)
    check("5 quick clicks on Like: the button ends matching the post", like.has_css_class("liked") == bool(row.tweet.get("liked")), f"was {was}, now {row.tweet.get('liked')}")
    check("… and the animation is cleaned up", not like.has_css_class("pop"))

    # Open a post and go back with the mouse (this once crashed).
    for i in range(3):
        target = following.list_box.get_row_at_index(1 + i)
        following.scroll_to_row(target)
        yield 0.6
        click(target, 0.985, 0.5)  # (the row's right edge: no text or links there)
        yield 1.5
        page = visible_page(window)
        opened = isinstance(page, TweetDetailPage)
        back = next((b for b in find_all(page, lambda w: isinstance(w, Gtk.Button) and mapped(w) and w.has_css_class("back"))), None)
        click(back)
        yield 1.2
        check(f"open a post and go back ({i + 1})", opened and visible_page(window).get_tag() == "home")

    # The new-posts pill, twice: what the poller does, then a click on the pill.
    for i in range(2):
        following.scroll_to_top()
        window.sidecar.fresh(window.sidecar.call, "timeline", {"kind": "following"}, lambda result, error: window.on_timeline_polled("following", (result or {}).get("list") or []))
        yield 1.5
        first = following.list_box.get_row_at_index(0)
        offered = following._new_posts.get_visible()
        click(following._new_posts)
        yield 2.5
        check(f"new-posts pill {i + 1}: offered, and brings the new posts", offered and following.list_box.get_row_at_index(0) is not first)
    check("no new post keeps its highlight", not find_all(following.list_box, lambda w: isinstance(w, TweetRow) and w.has_css_class("fresh")))
    check("nothing was opened in the browser", not launched, str(launched))

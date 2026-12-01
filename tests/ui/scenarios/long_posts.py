"""A long post shows its first lines on timelines with "Show more"; a click shows the rest (and
"Show less" folds it again) without opening the post; short posts have no button; the post's own
page shows it in full."""


def scenario(app):
    from perch.tweet_detail import TweetDetailPage
    from perch.tweet_row import TweetRow

    window = app._window()
    yield 3.0
    following = window._views["following"]
    rows = [following.list_box.get_row_at_index(i) for i in range(10)]
    rows = [r for r in rows if isinstance(r, TweetRow)]
    long_row = next((r for r in rows if r.tweet.get("fullText", "").startswith("Some notes after a month")), None)
    check("the long post is in the timeline", long_row is not None and long_row.long_text is not None)
    following.scroll_to_row(long_row)
    yield 1.0
    button = long_row.long_text._button
    clip = long_row.long_text._clip
    body_height = clip.get_first_child().get_height()
    check("it shows only its first lines", button.get_visible() and clip.get_height() <= 210 and body_height > clip.get_height() + 100, f"shown {clip.get_height()}px of {body_height}px")
    check("… with 'Show more'", button.get_label() == "Show more")
    shown = [r for r in rows if r is not long_row and r.long_text is not None and r.long_text._button.get_visible()]
    check("short posts have no 'Show more'", not shown, str(len(shown)))
    shot("long-collapsed")

    def show_button():
        """Scroll so the button is on screen (an expanded post can be taller than the window)."""
        scroller = following._scroller
        ok, point = button.compute_point(scroller, Graphene.Point().init(0, 0))
        adjustment = scroller.get_vadjustment()
        if ok and not (0 <= point.y <= scroller.get_height() - button.get_height()):
            adjustment.set_value(adjustment.get_value() + point.y - scroller.get_height() / 2)
        yield 0.6

    row_height = long_row.get_height()
    yield from show_button()
    click(button)
    yield from until(lambda: button.get_label() == "Show less")
    check("'Show more' shows the whole post", clip.get_height() >= body_height - 2 and long_row.get_height() > row_height + 100, f"shown {clip.get_height()}px of {body_height}px")
    check("… doesn't open the post", visible_page(window).get_tag() == "home")
    check("… and becomes 'Show less'", button.get_label() == "Show less" and button.get_visible())
    shot("long-expanded")
    yield from show_button()
    click(button)
    yield from until(lambda: button.get_label() == "Show more" and clip.get_height() <= 210)
    check("'Show less' folds it again", clip.get_height() <= 210 and button.get_label() == "Show more", f"shown {clip.get_height()}px, button {button.get_label()!r}")

    # Narrow window: still cut, button still there; wide again: the same.
    window.set_default_size(360, 760)
    yield 2.0
    following.scroll_to_row(long_row)
    yield from until(lambda: button.get_visible() and clip.get_height() <= 210)
    check("at 360px: cut, with 'Show more'", button.get_visible() and clip.get_height() <= 210, f"shown {clip.get_height()}px, button visible {button.get_visible()}")
    window.set_default_size(900, 760)
    yield 2.0

    # Its own page shows it in full, no button.
    following.scroll_to_row(long_row)
    yield 0.8
    click(long_row, 0.985, 0.04)
    yield from until(lambda: visible_page(window).get_tag() != "home", 8)
    yield 1.0
    page = visible_page(window)
    detail = next((w for w in find_all(page, lambda w: isinstance(w, TweetRow) and w.has_css_class("tweet-detail"))), None)
    check("the post's page shows it in full (no 'Show more')", isinstance(page, TweetDetailPage) and detail is not None and detail.long_text is None)
    window._nav.pop_to_tag("home")
    yield 1.0

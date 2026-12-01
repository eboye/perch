"""A post with a Community Note shows it under the post ("Readers added context"), with working
links, and "Rate it on X"."""


def scenario(app):
    from perch.tweet_row import TweetRow

    window = app._window()
    yield 3.0
    following = window._views["following"]
    noted = next((r for r in [following.list_box.get_row_at_index(i) for i in range(8)] if isinstance(r, TweetRow) and r.tweet.get("communityNote")), None)
    check("a post with a note is in the timeline", noted is not None)
    cards = find_all(noted, lambda w: w.has_css_class("community-note"))
    check("… and shows one note card", len(cards) == 1)
    others = [r for r in [following.list_box.get_row_at_index(i) for i in range(8)] if isinstance(r, TweetRow) and r is not noted]
    check("posts without a note show none", not any(find_all(r, lambda w: w.has_css_class("community-note")) for r in others))
    following.scroll_to_row(noted)
    yield 0.8
    labels = find_all(cards[0], lambda w: isinstance(w, Gtk.Label))
    texts = [label.get_text() for label in labels]
    check("… titled 'Readers added context'", "Readers added context" in texts, str(texts))
    check("… with the note's text", any(t.startswith("Chronological timelines") for t in texts))
    shot("community-note")

    # A link in the note, clicked where its words are.
    note_text = next(label for label in labels if label.get_text().startswith("Chronological"))
    index = note_text.get_text().index("docs.flatpak.org")
    rect = note_text.get_layout().index_to_pos(len(note_text.get_text()[:index].encode()) + 3)
    ox, oy = note_text.get_layout_offsets()
    click(note_text, (rect.x / 1024 + ox) / note_text.get_width(), (rect.y / 1024 + rect.height / 2048 + oy) / note_text.get_height())
    yield from until(lambda: launched)
    check("clicking a link in the note opens it", launched == ["https://docs.flatpak.org/en/latest/"], str(launched))

    rate = next(label for label in labels if label.get_text() == "Rate it on X")
    _ink, logical = rate.get_layout().get_pixel_extents()
    click(rate, (logical.width / 2) / rate.get_width(), 0.5)
    yield from until(lambda: len(launched) >= 2)
    check("'Rate it on X' opens the note on X", launched[-1:] == ["https://twitter.com/i/birdwatch/t/900007?source=6"], str(launched[-1:]))
    check("… and Perch stays where it was", visible_page(window).get_tag() == "home")

"""Links in posts open inside Perch when they're X links (hashtags → search, profiles), anything else
in the browser; profiles, lists and post pages open; pictures load into them."""


def scenario(app):
    import base64

    from perch import motion
    from perch.profile import ProfilePage
    from perch.search import SearchPage
    from perch.tweet_row import TweetRow

    window = app._window()
    yield 3.0
    following = window._views["following"]

    def click_link_text(label, text):
        """Click on the words ``text`` in a label (where they are on screen)."""
        whole = label.get_text()
        index = whole.index(text)
        rect = label.get_layout().index_to_pos(len(whole[:index].encode()) + 1)
        ox, oy = label.get_layout_offsets()
        click(label, (rect.x / 1024 + ox + 2) / label.get_width(), (rect.y / 1024 + rect.height / 2048 + oy) / label.get_height())

    def post_label(containing):
        for i in range(10):
            row = following.list_box.get_row_at_index(i)
            if isinstance(row, TweetRow):
                for label in find_all(row, lambda w: isinstance(w, Gtk.Label) and w.has_css_class("tweet-text")):
                    if containing in label.get_text():
                        return row, label
        return None, None

    # A hashtag opens a search in Perch.
    row, label = post_label("#UX")
    following.scroll_to_row(row)
    yield 0.8
    click_link_text(label, "#UX")
    yield from until(lambda: visible_page(window).get_tag() != "home", 8)
    yield 0.5
    page = visible_page(window)
    check("a hashtag opens its search in Perch", isinstance(page, SearchPage), type(page).__name__)
    window._nav.pop_to_tag("home")
    yield 1.0

    # A link to another site goes to the browser.
    row, label = post_label("docs.flatpak.org")
    following.scroll_to_row(row)
    yield 0.8
    click_link_text(label, "docs.flatpak.org")
    yield from until(lambda: launched)
    check("a link to another site goes to the browser", launched == ["https://docs.flatpak.org/en/latest/"] and visible_page(window).get_tag() == "home", str(launched))

    # A name opens the profile.
    first = following.list_box.get_row_at_index(0)
    name = next(w for w in find_all(first, lambda w: isinstance(w, Gtk.Label) and w.get_text() == first.tweet["tweetBy"]["fullName"]))
    following.scroll_to_row(first)
    yield 0.6
    click(name, 0.3, 0.5)
    yield from until(lambda: visible_page(window).get_tag() != "home", 8)
    yield 0.5
    page = visible_page(window)
    check("a name opens the profile in Perch", isinstance(page, ProfilePage) and page.handle == first.tweet["tweetBy"]["userName"], type(page).__name__)
    window._nav.pop_to_tag("home")
    yield 1.0

    window.open_lists()
    yield 2.0
    check("the lists page opens", type(visible_page(window)).__name__ == "ListsPage")
    window._nav.pop_to_tag("home")
    yield 1.0

    # Banners (profile, list) load the way motion.load_picture does it for big pictures.
    picture = Gtk.Picture()
    pixels = GLib.Bytes.new(bytes([10, 200, 10, 255]) * 16)
    png = Gdk.MemoryTexture.new(4, 4, Gdk.MemoryFormat.R8G8B8A8, pixels, 16).save_to_png_bytes().get_data()
    motion.load_picture("data:image/png;base64," + base64.b64encode(png).decode(), picture, cache=False, disk=True)
    yield 1.0
    check("a banner-style picture (not kept in memory) loads", picture.get_paintable() is not None)

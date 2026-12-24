import unittest
from datetime import datetime, timedelta
from app import parse, select


class NewsTests(unittest.TestCase):
    def test_filter(self):
        def items(title):
            return parse(f"""<rss><channel><item><title>{title}</title>
                <link>https://example.org/article</link>
                <pubDate>Tue, 22 Dec 2026 10:45:44 EST</pubDate>
                </item></channel></rss>""".encode(), "Harpists")
        self.assertFalse(items("Harp seals return"))
        self.assertTrue(items("Harpist wins award"))

    def test_ranking(self):
        now = datetime.now().astimezone().replace(hour=12)
        stories = [(now, "A", "Harpist wins award", "a"),
                   (now, "B", "Harpist wins award!", "b"),
                   (now - timedelta(hours=2), "C", "Harp concert announced", "c"),
                   (now - timedelta(days=31), "D", "Harp festival opens", "d")]
        self.assertEqual(select(stories, now), [stories[0], stories[2], stories[3]])


class EventTests(unittest.TestCase):
    def test_calendar_and_expiry(self):
        from events import listings
        from datetime import date
        page = listings(date(2027, 1, 16))
        self.assertEqual(page.count("<article>"), 8)
        self.assertEqual(page.count("<details>"), 20)
        self.assertEqual(page.count("Suzuki Harp Unit 1"), 2)
        july = listings(date(2027, 7, 1))
        self.assertNotIn("June 2027", july)
        self.assertIn("Suzuki Harp Unit 1", july)
        self.assertIn("15–17", page)
        self.assertLess(page.index("January 2027"), page.index("March 2027"))
        self.assertIn("Winter Harp Festival", page)
        for excluded in ("February 2027", "Wire Branch", "Draíocht", "Bullen Academy • Orchestral harp"):
            self.assertNotIn(excluded, page)
        self.assertIn("Bullen Academy • Toronto residency", page)
        self.assertNotIn("Winter Harp Festival", listings(date(2027, 1, 18)))
        self.assertIn("No upcoming", listings(date(2028, 1, 1)))


class FeedTests(unittest.TestCase):
    def test_expanded_news(self):
        now = datetime.now().astimezone()
        stories = [(now, "A", f"Harpist {i}", str(i)) for i in range(20)]
        self.assertEqual(len(select(stories * 2, now)), 20)

    def test_all_channel_uploads(self):
        import videos
        now = datetime.now().astimezone()
        items = [(now, "Artist", "Solo", str(i), False) for i in range(18)]
        self.assertEqual(videos.select(items * 2, now), items)

    def test_videos(self):
        import videos
        from app import video_rows
        data = b"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="urn:youtube">
        <entry><title>Harp &amp; flute</title><yt:videoId>12345678901</yt:videoId>
        <published>2026-01-01T12:00:00Z</published><link href="/shorts/12345678901"/></entry>
        </feed>"""
        posts = videos.parse(data, "Artist")
        self.assertTrue(posts[0][-1])
        self.assertIn("Harp &amp; flute", video_rows(posts))
        self.assertFalse(videos.parse(data.replace(b"Harp", b"Tutorial"), "Artist"))
        self.assertFalse(videos.parse(data.replace(b"12345678901", b"invalid"), "Artist"))
        self.assertEqual(videos.select(posts * 2, posts[0][0]), posts)


class LinkTests(unittest.TestCase):
    def test_external_links_and_navigation(self):
        from html.parser import HTMLParser
        from app import news_rows, page_html, video_rows
        from events import listings

        links = []

        class Anchors(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag == "a":
                    links.append(dict(attrs))

        now = datetime(2027, 1, 1)
        rows = news_rows([(now, "Press", "News", "https://example.org")], now)
        rows += video_rows([(now, "Artist", "Solo", "12345678901", False)])
        rows += listings(now.date())
        Anchors().feed(page_html(now, "news", "", rows).decode())
        self.assertGreater(len(links), 5)
        for link in links:
            if link["href"].startswith("/"):
                self.assertNotIn("target", link)
            else:
                self.assertEqual(link["target"], "_blank")
                self.assertIn("noopener", link["rel"].split())


class LocationTests(unittest.TestCase):
    def test_location_sources(self):
        from locations import news_location, artist_location
        self.assertIn("Headline: Omaha", news_location("Concert in Omaha", "Daily Camera"))
        self.assertIn("Publisher: Boulder", news_location("Holiday harp", "Daily Camera"))
        self.assertIn("unavailable", news_location("Holiday harp", "Unknown"))
        self.assertIn("Artist: Canada", artist_location("HarpistKT"))

    def test_channel_page(self):
        import videos
        data = b'{"lockupViewModel":{"url":"https://i.ytimg.com/vi/abcdefghijk/hq.jpg","title":{"content":"Harp solo"},"accessibilityLabel":"3 weeks ago"}}'
        posts = videos.channel_page(data, "Artist")
        self.assertEqual(posts[0][3], "abcdefghijk")
        self.assertEqual(videos.upload_label(posts[0][0]), "Uploaded 3 weeks ago")
        self.assertEqual(videos.upload_label(datetime(2026, 12, 5)), "Uploaded Dec 05, 2026")
        self.assertEqual(videos.upload_label(None), "Upload date unavailable")
        now = datetime.now().astimezone()
        dated = (now, "Artist", "Harp solo", "abcdefghijk", False)
        self.assertEqual(videos.select(posts + [dated], now), [dated])


class VideoOrderTests(unittest.TestCase):
    def test_mixed_dates_and_formats(self):
        import videos
        now = datetime(2027, 3, 31, 12)
        items = [(None, "A", "Unknown", "a", False),
                 ("1 month ago", "B", "Older", "b", False),
                 (now - timedelta(days=4), "C", "Recent", "c", True),
                 ("1 week ago", "A", "Middle", "d", False),
                 ("1 hour ago", "A", "Duplicate", "b", False),
                 ("2 days ago", "B", "Latest", "e", False)]
        exact = (now - timedelta(days=20), "B", "Exact", "b", True)
        self.assertEqual(videos.select(items + [exact], now),
                         [items[5], items[2], items[3], exact, items[0]])
        self.assertEqual(videos.upload_time("1 month ago", now), datetime(2027, 2, 28, 12))


class DiscoveryTests(unittest.TestCase):
    def test_search_metadata(self):
        import videos
        data = b'{"videoRenderer":{"videoId":"abcdefghijk","ownerText":{"runs":[{"text":"New artist"}]},"title":{"runs":[{"text":"Jazz harp live"}]},"publishedTimeText":{"simpleText":"3mo ago"}}}'
        self.assertEqual(videos.search_page(data, "Jazz")[0][:2], ("3 months ago", "New artist"))
        for title in [b"Jazz guitar", b"Harp tutorial", b"Blues harp solo"]:
            self.assertFalse(videos.search_page(data.replace(b"Jazz harp live", title), "Jazz"))


class StorageTests(unittest.TestCase):
    def test_reuse_and_fallback(self):
        import app
        from unittest.mock import patch
        now = datetime.now().astimezone()
        jobs = [("artist", {"artist": "url"}, None)]
        rows = [(now, "artist", "Harp", "key", False)]
        with patch.object(app.storage, "URI", "test"), patch.object(
                app.storage, "read", return_value={"url": (now, rows)}), patch.object(
                app.storage, "save"), patch.object(app, "fetch", return_value=None) as fetch:
            self.assertEqual(app.collect(jobs, now), ([rows], 0))
            fetch.assert_not_called()
            self.assertEqual(app.collect(jobs, now + timedelta(hours=2)), ([rows], 1))
            fetch.assert_called_once()

    def test_health_does_not_fetch(self):
        import app
        from unittest.mock import Mock
        start = Mock()
        self.assertEqual(app.application({"PATH_INFO": "/healthz", "REQUEST_METHOD": "GET"}, start), [b"OK"])
        self.assertEqual(start.call_args.args[0], "200 OK")

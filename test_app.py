import unittest
from datetime import datetime, timedelta
from app import parse, select


class NewsTests(unittest.TestCase):
    def test_filter(self):
        def items(title):
            return parse(f"""<rss><channel><item><title>{title}</title>
                <link>https://example.org/article</link>
                <pubDate>Tue, 22 Dec 2026 10:45:44 EST</pubDate>
                </item></channel></rss>""".encode(), "ScienceDaily")
        self.assertFalse(items("Ancient forests become reefs"))
        self.assertTrue(items("Sea turtles return"))

    def test_ranking(self):
        now = datetime.now().astimezone().replace(hour=12)
        stories = [(now, "A", "Sea turtles return", "a"),
                   (now, "B", "Sea turtles return!", "b"),
                   (now - timedelta(hours=2), "C", "Dogs find homes", "c"),
                   (now - timedelta(days=8), "D", "Cats rescued", "d")]
        self.assertEqual(select(stories, now), [stories[2], stories[0]])

import gzip
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from html import escape, unescape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.request import Request, urlopen

FEEDS = {
    "The Guardian": "https://www.theguardian.com/world/animals/rss",
    "BBC News": "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml",
    "The New York Times": "https://rss.nytimes.com/services/xml/rss/nyt/Science.xml",
    "The Independent": "https://www.independent.co.uk/topic/animals/rss",
    "ScienceDaily": "https://www.sciencedaily.com/rss/plants_animals/animals.xml",
}
TOPIC = re.compile(
    r"\b(dog|puppy|puppie|canine|cat|kitten|feline|pet|animal|wildlife|zoo|"
    r"mammal|bird|seabird|puffin|penguin|duck|goose|geese|chicken|poultry|"
    r"eagle|owl|fish|shark|whale|dolphin|seal|otter|coral|octopus|turtle|"
    r"reptile|snake|frog|lizard|insect|bee|ant|spider|butterfly|butterflie|"
    r"bear|panda|wolf|wolve|deer|fox|foxe|horse|cow|cattle|pig|sheep|rat|"
    r"mouse|mice|rabbit|bat|squirrel|lion|tiger|leopard|cheetah|elephant|"
    r"rhino|gorilla|monkey|ape|chimpanzee|primate|kangaroo|dinosaur)s?\b", re.I)
PETS = re.compile(r"\b(dogs?|puppy|puppies|cats?|kittens?|pets?)\b", re.I)


def parse(data, source):
    import xml.etree.ElementTree as ET
    if data.startswith(b"\x1f\x8b"):
        data = gzip.decompress(data)
    stories = []
    for item in ET.fromstring(data).findall("./channel/item"):
        title = unescape(item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not title or not link.startswith(("https://", "http://")):
            continue
        if not TOPIC.search(title) or "/stage/" in link or "/commentisfree/" in link:
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "").astimezone()
        except (ValueError, TypeError, OverflowError):
            continue
        stories.append((published, source, title, link))
    return stories


def fetch(source):
    try:
        request = Request(FEEDS[source], headers={"User-Agent": "PawPress/1.0"})
        with urlopen(request, timeout=8) as response:
            return parse(response.read(4000000), source)
    except Exception as error:
        print(source, error, flush=True)
        return None


def select(stories, now):
    pool = [s for s in stories if now - timedelta(days=7) <= s[0] <= now]
    chosen = []
    while pool and len(chosen) < 5:
        def score(s):
            hours = (now - s[0]).total_seconds() / 3600
            repeats = sum(p[1] == s[1] for p in chosen)
            return (s[0].date() == now.date(),
                    8 * bool(PETS.search(s[2])) - hours - 6 * repeats)
        pick = max(pool, key=score)
        chosen.append(pick)
        words = set(re.findall(r"\w+", pick[2].lower()))
        def distinct(s):
            other = set(re.findall(r"\w+", s[2].lower()))
            return s[3] != pick[3] and len(words & other) < .65 * len(words | other)
        pool = list(filter(distinct, pool))
    return chosen


lock = Lock()
cache = {}


def edition():
    with lock:
        now = datetime.now().astimezone()
        if cache and now < cache["expires"] and now.date() == cache["date"]:
            return cache["page"]
        with ThreadPoolExecutor(5) as workers:
            results = list(workers.map(fetch, FEEDS))
        count = sum(r is not None for r in results)
        picks = select([s for batch in results if batch for s in batch], now)
        rows = ""
        for i, (date, source, title, link) in enumerate(picks, 1):
            stamp = "Today" if date.date() == now.date() else date.strftime("%b %d")
            rows += f'<a href="{escape(link)}"><b>0{i}</b><div><small>{source} · {stamp}</small><h2>{escape(title)}</h2></div><span>↗</span></a>'
        if not rows:
            rows = "<p>No recent stories available. Try again in a few minutes.</p>"
        page = Path(__file__).with_name("index.html").read_text().replace(
            "@date", now.strftime("%A, %B %d, %Y")).replace(
            "@status", f"{count} of 5 feeds available · Checked {now:%H:%M %Z}").replace(
            "@stories", rows).encode()
        cache.update(page=page, date=now.date(),
                     expires=now + timedelta(minutes=60 if count == 5 and picks else 5))
        return page


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] != "/":
            return self.send_error(404)
        page = edition()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)


if __name__ == "__main__":
    print("Visit http://127.0.0.1:8000", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()

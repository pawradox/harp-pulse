import gzip
import os
import sys
from collections import Counter
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from html import escape, unescape
from wsgiref.simple_server import make_server
from pathlib import Path
from threading import Lock
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import storage
import videos
from events import listings
from locations import artist_location, news_location


def news_url(query):
    return "https://news.google.com/rss/search?" + urlencode({
        "q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"
    })


QUERIES = {
    "Harp repertoire": '"harp concerto" OR "harp competition" OR "harp orchestra" OR "harp quartet"',
    "Harp traditions": '"Celtic harp" OR "Irish harp" OR "pedal harp" OR "Welsh harp" OR "electric harp"',
    "Harpists": "harpist OR harpists",
    "Harp music": '"harp concert" OR "harp music" OR "harp festival" OR "harp recital" OR "harp ensemble"',
}
FEEDS = {name + suffix: news_url(query + suffix)
         for name, query in QUERIES.items() for suffix in (" when:30d", "")}
TOPIC = re.compile(r"\b(?:harpists?|(?:Celtic|Irish|Welsh|pedal|electric) harps?|harp (?:competitions?|orchestras?|quartets?|concerts?|concertos?|music|festivals?|recitals?|ensembles?))\b", re.I)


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
        publisher = (item.findtext("source") or "").strip()
        if publisher:
            title = title.removesuffix(" - " + publisher)
        if not TOPIC.search(title):
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "").astimezone()
        except (ValueError, TypeError, OverflowError):
            continue
        stories.append((published, publisher or source, title, link))
    return stories


def fetch(source, feeds, parser):
    try:
        request = Request(feeds[source], headers={"User-Agent": "HarpPress/1.0"})
        with urlopen(request, timeout=8) as response:
            return parser(response.read(4000000), source)
    except Exception as error:
        print(source, error, flush=True)
        return None


def headline_words(title):
    words = set(re.findall(r"\w+", title.lower()))
    # Syndicated headlines often describe the same incident in different words.
    if words & {"bride", "groom", "officiant", "wedding"}:
        words.add("wedding")
    return words


def select(stories, now):
    pool = list({s[3]: s for s in stories if s[0] <= now}.values())
    publishers = Counter()
    terms = {s[3]: headline_words(s[2]) for s in pool}
    chosen = []
    while pool:
        def score(s):
            hours = (now - s[0]).total_seconds() / 3600
            repeats = publishers[s[1]]
            return (s[0].date() == now.date(),
                    -hours - 6 * repeats)
        # Mix performance coverage with profiles and other harpist news.
        def performance(story):
            return bool(re.search(r"\bharp (concert|music|festival|recital|ensemble)", story[2], re.I))

        if chosen:
            alternate = [s for s in pool if performance(s) != performance(chosen[-1])]
        else:
            alternate = []
        pick = max(alternate or pool, key=score)
        chosen.append(pick)
        publishers[pick[1]] += 1
        words = terms[pick[3]]
        def distinct(s):
            other = terms[s[3]]
            shared = words & other
            if "wedding" in shared and abs(s[0] - pick[0]) < timedelta(days=7):
                return False
            specific = shared - {"a", "the", "and", "at", "to", "of", "on", "in", "for",
                                 "with", "harp", "harpist", "concert", "music", "is"}
            if len(specific) >= 3:
                return False
            return s[3] != pick[3] and len(words & other) < .65 * len(words | other)
        pool = list(filter(distinct, pool))
    return chosen


locks = {"news": Lock(), "videos": Lock()}
cache = {}


def page_html(now, tab, status, rows):
    titles = {"news": "Daily harp news", "events": "Events", "videos": "Harp videos"}
    template = Path(__file__).with_name("index.html").read_text()
    for name in titles:
        template = template.replace("@" + name, 'aria-current="page"' if tab == name else "")
    return (template.replace("@date", now.strftime("%A, %B %d, %Y"))
            .replace("@title", titles[tab]).replace("@status", status)
            .replace("@stories", rows).encode())


def video_rows(picks, discover=False):
    cards = []
    for date, source, title, key, short in picks:
        stamp = escape(videos.upload_label(date))
        kind = "Short" if short else "Video"
        cards.append(f'<a target="_blank" rel="noopener noreferrer" href="https://www.youtube.com/watch?v={key}">'
                     f'<img loading="lazy" referrerpolicy="no-referrer" alt="" '
                     f'src="https://i.ytimg.com/vi/{key}/hqdefault.jpg">'
                     f'<div><small>{escape(source)}</small><div class="upload">{stamp}</div>'
                     f'<h2>{escape(title)}</h2>{artist_location(source)}<p>YouTube {kind} ↗</p></div></a>')
    if discover:
        switch = '<a class="discover" href="/videos">← All videos</a>'
    else:
        switch = '<a class="discover" href="/videos?discover=1">Discover more artists →</a>'
    if not cards:
        return switch + "<p>No videos available. Try again in a few minutes.</p>"
    return switch + '<div class="videos">' + ''.join(cards) + '</div>'


def news_rows(picks, now):
    rows = ""
    for i, (date, source, title, link) in enumerate(picks, 1):
        stamp = "Today" if date.date() == now.date() else date.strftime("%b %d, %Y")
        rows += f'<a target="_blank" rel="noopener noreferrer" href="{escape(link)}"><b>{i:02}</b><div><small>{escape(source)} · {stamp}</small><h2>{escape(title)}</h2>{news_location(title, source)}</div><span>↗</span></a>'
    return rows


def collect(jobs, now):
    by_url = {feeds[source]: (source, feeds, parser) for source, feeds, parser in jobs}
    saved = {}
    if storage.URI:
        try:
            saved = storage.read(list(by_url))
        except Exception as error:
            print("Database read failed:", type(error).__name__)
    pending = [url for url in by_url if url not in saved or
               now - saved[url][0] >= timedelta(hours=1)]
    updates = {}
    if pending:
        with ThreadPoolExecutor(min(10, len(pending))) as workers:
            updates = dict(zip(pending, workers.map(lambda url: fetch(*by_url[url]), pending)))
        if storage.URI:
            try:
                storage.save(updates, now)
            except Exception as error:
                print("Database write failed:", type(error).__name__)
    results = [updates.get(url) or saved.get(url, (None, None))[1] for url in by_url]
    stale = sum(not batch and url in saved for url, batch in updates.items())
    return results, stale


def edition(tab, discover=False):
    is_video = tab == "videos"
    feeds, parser, choose = (videos.FEEDS, videos.parse, videos.select) if is_video else (FEEDS, parse, select)
    with locks[tab]:
        now = datetime.now().astimezone()
        saved = cache.get(tab)
        if saved and now < saved["expires"] and now.date() == saved["date"]:
            return saved["discover" if discover else "page"]
        jobs = [(source, feeds, parser) for source in feeds]
        if is_video:
            jobs.extend((source, videos.PAGES, videos.channel_page) for source in videos.PAGES)
            jobs.extend((term, videos.SEARCHES, videos.search_page) for term in videos.SEARCHES)
        results, stale = collect(jobs, now)
        count = sum(r is not None for r in results)
        picks = choose([item for batch in results if batch for item in batch], now)
        rows = video_rows(picks) if is_video else news_rows(picks, now)
        if not rows:
            rows = "<p>No recent posts available. Try again in a few minutes.</p>"
        status = f"{count} of {len(jobs)} sources available · Checked {now:%H:%M %Z}"
        if stale:
            status += f" · {stale} using older results"
        page = page_html(now, tab, status, rows)
        discovery = None
        if is_video:
            others = [item for item in picks if item[1] not in videos.CHANNELS]
            discovery = page_html(now, tab, status, video_rows(others, True))
        cache[tab] = dict(page=page, discover=discovery, date=now.date(),
                          expires=now + timedelta(minutes=60 if count == len(jobs) and not stale and picks else 5))
        return discovery if discover else page


def application(environ, start_response):
    path = environ["PATH_INFO"]
    status = "200 OK"
    if environ["REQUEST_METHOD"] not in ("GET", "HEAD"):
        status, page = "405 Method Not Allowed", b"Method not allowed"
    elif path == "/healthz":
        page = b"OK"
    elif path == "/events":
        now = datetime.now().astimezone()
        page = page_html(now, "events", "Curated listings · Checked Dec 23, 2026 · Confirm details with organizers",
                         listings(now.date()))
    elif path in ("/", "/videos"):
        discover = path == "/videos" and environ.get("QUERY_STRING") == "discover=1"
        page = edition("videos" if path == "/videos" else "news", discover)
    else:
        status, page = "404 Not Found", b"Not found"
    start_response(status, [("Content-Type", "text/html; charset=utf-8"),
                            ("Content-Length", str(len(page)))])
    return [] if environ["REQUEST_METHOD"] == "HEAD" else [page]


if __name__ == "__main__":
    if storage.URI:
        storage.initialize()
    if "--serve" in sys.argv:
        from waitress import serve
        serve(application, host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
    else:
        print("Visit http://127.0.0.1:8000", flush=True)
        with make_server("127.0.0.1", 8000, application) as server:
            server.serve_forever()

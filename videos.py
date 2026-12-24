"""Read public YouTube Atom metadata only. Playback stays on YouTube."""
import json
import re
from urllib.parse import urlencode
from calendar import monthrange
from datetime import datetime, timedelta
from xml.etree import ElementTree

CHANNELS = {
    "Amy Turk": "UCTyEKPXJjmtpYentN9gen7Q",
    "Harp Twins": "UC5X8wA2pn9sbD765c-rmkMg",
    "HarpistKT": "UCvYWyb5RZoBVCs67-Fd_xGQ",
}
FEEDS = {name: "https://www.youtube.com/feeds/videos.xml?channel_id=" + channel
         for name, channel in CHANNELS.items()}
EXCLUDE = re.compile(r"\b(jokes?|tutorials?|lessons?|vlog|announcement|interview|giveaway|"
                     r"unboxing|behind the scenes|how to|podcast|review|tickets|tour dates|"
                     r"reaction|listening party|livestream chat|practice tips|q&a)\b", re.I)


def parse(data, source):
    videos = []
    for entry in ElementTree.fromstring(data).findall("{*}entry"):
        title = (entry.findtext("{*}title") or "").strip()
        key = entry.findtext("{*}videoId") or ""
        if not title or EXCLUDE.search(title) or not re.fullmatch(r"[\w-]{11}", key, re.ASCII):
            continue
        try:
            stamp = entry.findtext("{*}published") or ""
            published = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone()
        except ValueError:
            continue
        short = any("/shorts/" in link.get("href", "") for link in entry.findall("{*}link"))
        videos.append((published, source, title, key, short))
    return videos


AGE = re.compile(r'"(?:accessibilityLabel|content)":"(?:Streamed |Premiered )?(\d+ (?:second|minute|hour|day|week|month|year)s? ago)"', re.I)


def upload_label(value):
    if isinstance(value, datetime):
        return value.strftime("Uploaded %b %d, %Y")
    return f"Uploaded {value}" if value else "Upload date unavailable"


def upload_time(value, now):
    """Estimate relative ages for sorting only, preserving the original label."""
    if isinstance(value, datetime) or value is None:
        return value
    count, unit, _ = value.lower().split()
    count = int(count)
    unit = unit.rstrip("s")
    if unit in ("month", "year"):
        months = count * (12 if unit == "year" else 1)
        year, month = divmod(now.year * 12 + now.month - 1 - months, 12)
        day = min(now.day, monthrange(year, month + 1)[1])
        return now.replace(year=year, month=month + 1, day=day)
    return now - timedelta(**{unit + "s": count})


def select(items, now):
    # Resolve duplicate IDs before sorting so an estimate never replaces an exact date.
    unique = {}
    for item in items:
        published, _, _, key, _ = item
        if isinstance(published, datetime) and published > now:
            continue
        if key not in unique or (published is not None and not isinstance(unique[key][0], datetime)):
            unique[key] = item

    def priority(item):
        stamp = upload_time(item[0], now)
        return (stamp is not None, stamp, isinstance(item[0], datetime))

    return sorted(unique.values(), key=priority, reverse=True)


def channel_page(data, source):
    """Supplement Atom with regular uploads. Channel cards lack exact dates."""
    cards = data.decode("utf-8").split('"lockupViewModel":')[1:]
    if not cards:
        raise ValueError("No public video cards")
    items = []
    for card in cards:
        key = re.search(r'i\.ytimg\.com/vi(?:_webp)?/([A-Za-z0-9_-]{11})/', card)
        prefix = '"title":{"content":'
        if not key or prefix not in card:
            continue
        try:
            title, _ = json.JSONDecoder().raw_decode(card.split(prefix, 1)[1])
        except ValueError:
            continue
        if isinstance(title, str) and title and not EXCLUDE.search(title):
            age = AGE.search(card)
            items.append((age[1] if age else None, source, title, key[1], False))
    return items


PAGES = {name: "https://www.youtube.com/@" + handle + "/videos"
         for name, handle in {"Amy Turk": "AmyTurkHarp", "Harp Twins": "Harptwins",
                              "HarpistKT": "HarpistKT"}.items()}


SEARCHES = {term: "https://www.youtube.com/results?" + urlencode(
    {"search_query": term, "hl": "en"})
    for term in ("harp solo performance", "harp concerto orchestra", "harp ensemble",
                 "Celtic harp live", "jazz harp live", "electric harp cover",
                 "arpa paraguaya en vivo", "harpe classique concert", "harp cover")}

INSTRUMENT = re.compile(r"\b(?:harps?|harpists?|harpes?|harpistes?|arpas?|arpistas?|clarsach)\b", re.I)
UNRELATED = re.compile(r"\b(?:blues harp|mouth harp|jaw harp|jew.s harp|harmonica|autoharp|"
                       r"harp seal|sacred harp|sleep|meditation|relaxing|ambient|ai generated|"
                       r"unboxing|comparison|learn|beginner|backing track|sheet music only)\b", re.I)
UNITS = {"s": "second", "m": "minute", "h": "hour", "d": "day", "w": "week",
         "mo": "month", "y": "year"}


def relative_age(text):
    match = re.search(r"\b(\d{1,3})\s*([a-z]+) ago\b", text.lower())
    if not match:
        return None
    number, unit = match.groups()
    unit = UNITS.get(unit, unit.rstrip("s"))
    if unit not in UNITS.values():
        return None
    return f"{number} {unit}{'' if number == '1' else 's'} ago"


def search_page(data, source):
    """Read public search result metadata, accepting only standard video cards."""
    cards = data.decode("utf-8").split('"videoRenderer":')[1:]
    if not cards:
        raise ValueError("No video search results")
    items = []
    for card in cards:
        try:
            video, _ = json.JSONDecoder().raw_decode(card)
            title = "".join(run["text"] for run in video["title"]["runs"]).strip()
            artist = video["ownerText"]["runs"][0]["text"].strip()
            key = video["videoId"]
            age = relative_age(video.get("publishedTimeText", {}).get("simpleText", ""))
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            continue
        if not artist or not re.fullmatch(r"[A-Za-z0-9_-]{11}", key):
            continue
        if not INSTRUMENT.search(title) or EXCLUDE.search(title) or UNRELATED.search(title):
            continue
        items.append((age, artist, title, key, False))
    return items

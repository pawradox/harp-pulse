"""Optional last successful feed snapshots in a private PostgreSQL database."""
import os
from datetime import datetime

URI = os.getenv("POSTGRES_URI") or os.getenv("DATABASE_URL")


def connect():
    import psycopg
    return psycopg.connect(URI, connect_timeout=5)


def initialize():
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS harp_feeds (
            url text PRIMARY KEY, checked timestamptz NOT NULL, items jsonb NOT NULL
        )""")


def read(urls):
    with connect() as db:
        rows = db.execute("SELECT url, checked, items FROM harp_feeds WHERE url = ANY(%s)",
                          (urls,)).fetchall()
    result = {}
    for url, checked, items in rows:
        for item in items:
            if item[0] and "T" in item[0]:
                item[0] = datetime.fromisoformat(item[0]).astimezone()
        result[url] = (checked, [tuple(item) for item in items])
    return result


def save(updates, now):
    from psycopg.types.json import Jsonb
    with connect() as db:
        for url, items in updates.items():
            if not items:
                continue
            payload = [[stamp.isoformat() if isinstance(stamp, datetime) else stamp, *rest]
                       for stamp, *rest in items]
            db.execute("""INSERT INTO harp_feeds (url, checked, items) VALUES (%s,%s,%s)
                ON CONFLICT (url) DO UPDATE SET checked=excluded.checked, items=excluded.items
                WHERE harp_feeds.checked < excluded.checked""", (url, now, Jsonb(payload)))

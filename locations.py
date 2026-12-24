"""Display only known place names, with their relationship to the item."""
import re
from html import escape

ARTISTS = {
    "Amy Turk": "United Kingdom",
    "Harp Twins": "Northern Illinois, USA",
    "HarpistKT": "Canada",
}

PUBLISHERS = {
    "Westmorland Gazette": "Cumbria, England",
    "Augusta Good News": "Augusta, Georgia, USA",
    "ABC News & Headlines – Australian Broadcasting Corporation": "Australia",
    "국민일보": "South Korea",
    "The Mayo News": "County Mayo, Ireland",
    "Donegal Live": "County Donegal, Ireland",
    "Daily Camera": "Boulder, Colorado, USA",
}

PLACES = {
    "Nicosia": "Nicosia, Cyprus", "Castlebar": "Castlebar, Ireland",
    "Bowers Auditorium": "Whiteville, North Carolina, USA",
    "Albuquerque": "Albuquerque, New Mexico, USA", "Omaha": "Omaha, Nebraska, USA",
    "Asunción": "Asunción, Paraguay", "Maghery": "Maghery, Ireland",
    "Belgrade": "Belgrade, Serbia", "San Diego": "San Diego, California, USA",
    "New York City": "New York City, USA", "Edinburgh": "Edinburgh, Scotland",
    "Toronto": "Toronto, Canada", "Dublin": "Dublin, Ireland",
    "Chicago": "Chicago, Illinois, USA", "Los Angeles": "Los Angeles, California, USA",
}
PLACE = re.compile(r"\b(?:" + "|".join(map(re.escape, PLACES)) + r")\b")


def location(text):
    return f'<div class="location">{escape(text)}</div>'


def news_location(title, publisher):
    if match := PLACE.search(title):
        return location("Headline: " + PLACES[match.group()])
    if publisher in PUBLISHERS:
        return location("Publisher: " + PUBLISHERS[publisher])
    return location("Location unavailable")


def artist_location(source):
    return location("Artist: " + ARTISTS[source] if source in ARTISTS else "Artist location unknown")

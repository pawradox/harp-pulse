"""Organizer listings checked December 23, 2026. Dates use the venue's calendar."""
from datetime import date, timedelta
from html import escape
from locations import location as location_label

# Include special events and intensives. Exclude routine classes and workshop series.
EVENTS = [
    ("online", "Online available", [
        ("Suzuki Harp Unit 1 • Teacher training", "Zoom or Emory, Virginia, USA", "Virginia Suzuki Institute offers the full course in either format. Every Child Can is required. Zoom participation has an extra fee.",
         "https://suzukiassociation.org/event/harp-unit-1-3/", ["2027-06-26/2027-07-03"]),
        ("Winter Harp Festival", "Online", "A weekend of harp tuition and performances with four guest tutors.",
         "https://www.winterharpfestival.com/", ["2027-01-15/2027-01-17"]),
    ]),
    ("venue", "In-person only as listed", [
        ("Virginia Harp Center Festival", "Arlington, Virginia, USA", "Attend performance classes, concerts and workshops with visiting artists.",
         "https://www.virginiaharpcenterfestival.com/", ["2027-03-12/2027-03-14"]),
        ("Wales Harp Festival", "Caernarfon, Wales", "The March 31 course combines individual and group teaching for all ages and levels.",
         "https://walesharpfestival.co.uk/", ["2027-03-30/2027-03-31"]),
        ("Edinburgh International Harp Festival", "Edinburgh, Scotland", "Explore the festival courses and guest artists at George Watson’s College.",
         "https://www.harpfestival.co.uk/", ["2027-04-02/2027-04-06"]),
        ("Donegal Adult Harp Weeks", "Maghery, Ireland", "Choose a week of small-group playing with Janet Harbison. Adults of all levels can attend as residents or day students.",
         "https://www.janetharbisonharp.com/course/donegal-adults-harp-weeks",
         ["2027-06-06/2027-06-12", "2027-06-13/2027-06-19", "2027-06-20/2027-06-26"]),
        ("American Harp Academy", "Winston-Salem, North Carolina, USA", "Private instruction, masterclasses and chamber coaching at the University of North Carolina School of the Arts.",
         "https://www.americanharpacademy.com/", ["2027-06-21/2027-06-26"]),
        ("Bullen Academy • Toronto residency", "Toronto, Canada", "A week of orchestral training at Meridian Arts Centre follows four online sessions in May and June. Apply by April 15.",
         "https://www.iharpfest.com/2027-home/programs/bullenacademyoforchestralharp", ["2027-07-05/2027-07-11"]),
        ("Donegal Harp Summer School", "Maghery, Ireland", "Irish harp workshops and sessions for all levels. Residential dates run August 8–14.",
         "https://www.janetharbisonharp.com/course/donegal-harp-summer-school", ["2027-08-09/2027-08-13"]),
        ("Clarsach and Folk Harp", "Benslow Music, England", "Lily Neill and Steph West lead a weekend exploring Eastern European music and Gaelic song.",
         "https://www.benslowmusic.org/courses/clarsach-and-folk-harp/", ["2027-10-15/2027-10-17"]),
        ("Tuscany Harp Retreat", "Pari, Italy", "A residential harp retreat with accommodation and meals included.",
         "https://hamars.uk/tuscany-harp-experience/", ["2027-05-03/2027-05-08"]),
        ("American Harp Society • Harp Ensemble Festival", "Allen, Texas, USA", "Four days of workshops, ensemble playing and concerts at the Marriott Dallas Allen Hotel & Convention Center.",
         "https://www.harpsociety.org/festfaq", ["2027-06-17/2027-06-20"]),
        ("Newbattle Abbey Harp Weekend", "Near Edinburgh, Scotland", "Join the workshops as a day visitor or stay at the abbey. Bring a harp or arrange a rental.",
         "https://www.ailierobertson.com/newbattle-abbey-harp-weekend", ["2027-06-25/2027-06-27"]),
    ]),
    ("pending", "Format unconfirmed", [
        ("The Harp Gathering • Pre-festival workshop", "Venue unconfirmed", "A separate workshop day precedes the anniversary festival. Check the organizer for the program.",
         "https://www.harpgathering.com/", ["2027-05-13"]),
        ("The Harp Gathering", "Venue unconfirmed", "The festival celebrates its 20th anniversary. Check the organizer for workshop and registration updates.",
         "https://www.harpgathering.com/", ["2027-05-14/2027-05-16"]),
        ("Huron Harp Fest", "Port Elgin, Ontario, Canada", "The organizer has announced the 2027 weekend. Check back for workshop details.",
         "https://huronharpfest.com/", ["2027-10-15/2027-10-17"]),
        ("Somerset Folk Harp Festival", "Venue unconfirmed", "Check the 2027 program for remote attendance options before booking.",
         "https://somersetharpfest.com/", ["2027-07-15/2027-07-18"]),
    ]),
]


def listings(today):
    months = {}
    for mode, label, events in EVENTS:
        for title, location, description, url, sessions in events:
            for session in sessions:
                dates = list(map(date.fromisoformat, session.split("/")))
                start, end = dates[0], dates[-1]
                if end < today:
                    continue
                month = max(start, today).replace(day=1)
                days = str(start.day) if start.month == end.month else f"{start:%b} {start.day}"
                if end != start:
                    days += "–" + (str(end.day) if end.month == start.month
                                   else f"{end:%b} {end.day}")
                place = location
                style = "cross-month" if start.month != end.month else ""
                row = (
                    f'<details><summary><time class="{style}" datetime="{start}">{start:%a}<strong>{days}</strong></time>'
                    f'<div><small class="{mode}">{escape(label)}</small>'
                    f'<div class="event-title">{escape(title)}</div>{location_label(place)}</div></summary>'
                    f'<p>{escape(description)}</p><a target="_blank" rel="noopener noreferrer" href="{escape(url)}">Organizer details ↗</a></details>'
                )
                while month <= end:
                    months.setdefault(month, []).append((start, row))
                    month = (month + timedelta(days=32)).replace(day=1)
    if not months:
        return '<p>No upcoming events listed.</p>'
    cards = []
    for month, rows in sorted(months.items()):
        entries = ''.join(row for _, row in sorted(rows))
        cards.append(f'<article><h2>{month:%B %Y}</h2>{entries}</article>')
    return ('<p>Choose an event for details and registration links.</p>'
            '<div class="calendar">' + ''.join(cards) + '</div>')

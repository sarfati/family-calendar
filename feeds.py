"""Reads Google / Outlook iCal links listed in feeds.json."""
import json, os, threading, time, urllib.request
from datetime import date, datetime, timedelta
import icalendar, recurring_ical_events
import weather

HERE = os.path.dirname(os.path.abspath(__file__))
COLORS = ["#4a5fc1", "#a3476b", "#6b7f1e", "#8c5a3c"]
current = {}  # feed id -> (member, events); keeps last good copy

def read(fid, url):
    with urllib.request.urlopen(url, timeout=30) as r:
        cal = icalendar.Calendar.from_ical(r.read())
    today = date.today()
    events = {}
    found = recurring_ical_events.of(cal).between(today - timedelta(60), today + timedelta(365))
    for n, ev in enumerate(found):
        if str(ev.get("STATUS", "")) == "CANCELLED":
            continue
        start = ev.decoded("DTSTART")
        end = ev.decoded("DTEND") if "DTEND" in ev else start
        clock = ""
        minutes = 0
        if isinstance(start, datetime):
            start = start.astimezone()  # server's local time
            end = end.astimezone()
            clock = start.strftime("%H:%M")
            span = int((end - start).total_seconds() // 60)
            minutes = span if 0 < span < 1440 else 0
            last = (end - timedelta(seconds=1)).date()
            first = start.date()
        else:  # all-day: DTEND is the day after the last day
            first, last = start, end - timedelta(1)
        day = first
        while day <= max(first, last) and (day - first).days < 62:
            events["%s-%d-%s" % (fid, n, day)] = {
                "title": str(ev.get("SUMMARY", "Busy")), "date": day.isoformat(),
                "time": clock if day == first else "", "who": fid,
                "len": minutes if day == first else 0,
                "repeat": "", "external": True,
                "location": str(ev.get("LOCATION", ""))}
            day += timedelta(1)
    return events

SYNC_LOCK = threading.Lock()

def sync():
    """Fetch every feed now. Returns the names that failed."""
    failed = []
    with SYNC_LOCK:
        try:
            with open(os.path.join(HERE, "feeds.json"), encoding="utf-8") as f:
                feeds = json.load(f)
            for i, feed in enumerate(feeds):
                fid = "feed%d" % i
                try:
                    member = {"name": feed["name"], "color": COLORS[i % len(COLORS)], "external": True}
                    current[fid] = (member, read(fid, feed["url"]))
                except Exception as err:  # don't print the private link
                    failed.append(str(feed.get("name")))
                    print("Could not read %s: %s" % (feed.get("name"), type(err).__name__), flush=True)
        except (OSError, ValueError) as err:
            failed.append("feeds.json")
            print("feeds.json:", type(err).__name__, flush=True)
    return failed

def refresh():
    while True:
        sync()
        time.sleep(900)

def merge(data):
    members = data["members"]
    # choices made on screen for imported calendars (color, owner), kept by name
    stored = [k for k, m in members.items() if m.get("external")]
    saved = {}
    for k in sorted(stored, key=lambda k: k.startswith("cal:")):  # "cal:" entries win
        m = members.pop(k)
        saved[m["name"]] = m
    people = list(members.items())
    for fid, (member, events) in list(current.items()):
        choice = saved.get(member["name"], {})
        member = dict(member, color=choice.get("color", member["color"]))
        who = choice.get("owner")
        if who is None:  # never assigned: match a person by name
            name = member["name"].strip().lower()
            who = next((k for k, m in people if m["name"].strip().lower() == name), "")
        else:
            member["owner"] = who
        if who and who in members:
            members[who].setdefault("calendars", []).append(
                {"name": member["name"], "color": member["color"]})
        else:
            members[fid] = member
            who = fid
        data["events"].update({k: dict(e, who=who) for k, e in events.items()})
    data["weather"] = weather.current
    return data

def start():
    weather.start()
    threading.Thread(target=refresh, daemon=True).start()

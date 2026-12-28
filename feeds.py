"""Reads Google / Outlook iCal links listed in feeds.json."""
import json, os, threading, time, urllib.parse, urllib.request
from datetime import date, datetime, timedelta
import icalendar, recurring_ical_events
import weather

HERE = os.path.dirname(os.path.abspath(__file__))
FEEDS_FILE = os.path.join(HERE, "feeds.json")
COLORS = ["#4a5fc1", "#a3476b", "#6b7f1e", "#8c5a3c"]
current = {}  # feed id -> (member, events); keeps last good copy
FILE_LOCK = threading.Lock()

def normalize_url(url):
    url = str(url or "").strip()
    if url.lower().startswith("webcal://"):
        url = "https://" + url[9:]
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL must start with http://, https://, or webcal://")
    return url

def load_feeds():
    if not os.path.exists(FEEDS_FILE):
        return []
    with open(FEEDS_FILE, encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []

def save_feeds(feeds):
    tmp = FEEDS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(feeds, f, indent=2)
    os.replace(tmp, FEEDS_FILE)

def list_feeds():
    """Return feed names and hosts without exposing private .ics URLs."""
    with FILE_LOCK:
        try:
            feeds = load_feeds()
        except (OSError, ValueError):
            return []
    out = []
    for f in feeds:
        if not isinstance(f, dict):
            continue
        url = str(f.get("url", ""))
        host = urllib.parse.urlparse(url).netloc if url else ""
        out.append({"name": str(f.get("name", "")), "host": host})
    return out

def add_feed(name, url):
    name = str(name or "").strip()
    if not name:
        raise ValueError("Calendar name is required")
    url = normalize_url(url)
    with FILE_LOCK:
        feeds = load_feeds()
        updated = False
        for f in feeds:
            if isinstance(f, dict) and str(f.get("name", "")).strip().lower() == name.lower():
                f["name"] = name
                f["url"] = url
                updated = True
                break
        if not updated:
            feeds.append({"name": name, "url": url})
        save_feeds(feeds)

def remove_feed(name):
    target = str(name or "").strip().lower()
    if not target:
        raise ValueError("Calendar name is required")
    with FILE_LOCK:
        feeds = load_feeds()
        kept = [f for f in feeds if not (isinstance(f, dict) and str(f.get("name", "")).strip().lower() == target)]
        save_feeds(kept)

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
            with FILE_LOCK:
                feeds = load_feeds()
            active = set()
            for i, feed in enumerate(feeds):
                fid = "feed%d" % i
                active.add(fid)
                try:
                    url = normalize_url(feed["url"])
                    member = {"name": feed["name"], "color": COLORS[i % len(COLORS)], "external": True}
                    current[fid] = (member, read(fid, url))
                except Exception as err:  # don't print the private link
                    failed.append(str(feed.get("name")))
                    print("Could not read %s: %s" % (feed.get("name"), type(err).__name__), flush=True)
            for fid in list(current.keys()):
                if fid not in active:
                    current.pop(fid, None)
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

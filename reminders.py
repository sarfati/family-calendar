"""Sends an ntfy push before each timed event. Settings are in ntfy.json.
Run "python3 reminders.py" to send a test message."""
import json, os, threading, time, urllib.request
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
SENT = os.path.join(HERE, "reminders-sent.json")

def settings():
    with open(os.path.join(HERE, "ntfy.json"), encoding="utf-8") as f:
        return json.load(f)

def publish(cfg, title, message):
    body = json.dumps({"topic": cfg["topic"], "title": title, "message": message}).encode()
    headers = {"Content-Type": "application/json"}
    if cfg.get("token"):
        headers["Authorization"] = "Bearer " + cfg["token"]
    urllib.request.urlopen(urllib.request.Request(cfg["url"], body, headers), timeout=15).close()

def happens(e, day):
    first = date.fromisoformat(e["date"])
    if day < first:
        return False
    repeat = e.get("repeat")
    if repeat and day.isoformat() in str(e.get("skip", "")).split(","):
        return False
    if repeat == "w" and e.get("until") and day.isoformat() > e["until"]:
        return False
    if repeat == "w":
        return day.weekday() == first.weekday()
    if repeat == "y":
        return (day.month, day.day) == (first.month, first.day)
    return day == first

def due(data, now, minutes):
    """Yields (key, title, message) for events starting within `minutes`."""
    for eid, e in data["events"].items():
        if not e.get("time"):
            continue
        for day in (now.date(), now.date() + timedelta(1)):
            if not happens(e, day):
                continue
            start = datetime.combine(day, datetime.strptime(e["time"], "%H:%M").time())
            if timedelta(0) <= start - now <= timedelta(minutes=minutes):
                names = [data["members"][w]["name"] for w in str(e.get("who", "")).split(",")
                         if w in data["members"]]
                parts = [e["time"], ", ".join(names), e.get("location", "")]
                yield ("%s|%s|%s" % (eid, day, e["time"]), e["title"],
                       " | ".join(p for p in parts if p))

def todo_due(data, now, cfg):
    """Yields (key, title, message) for task reminders that are due right now.
    A reminder fires during the 10 minutes after its time."""
    first_hour, last_hour = cfg.get("todo_hours", [8, 22])
    grace = timedelta(minutes=10)
    for tid, t in data.get("todos", {}).items():
        mode = t.get("remind") or ""
        if t.get("done") or not mode:
            continue
        try:
            created = datetime.fromtimestamp(t.get("created", 0) / 1000)
            due_day = date.fromisoformat(t["due"]) if t.get("due") else None
            due_time = datetime.strptime(t.get("dueTime") or "09:00", "%H:%M").time()
            slots = []
            if mode.startswith("due"):
                if due_day:
                    slots.append(datetime.combine(due_day, due_time) - timedelta(minutes=int(mode[3:])))
            else:
                today = now.date()
                if today >= created.date() and (not due_day or today <= due_day):
                    if mode == "daily":
                        at = datetime.strptime(t.get("at") or "09:00", "%H:%M").time()
                        slots.append(datetime.combine(today, at))
                    elif mode.startswith("h"):
                        for hour in range(first_hour, last_hour + 1, int(mode[1:])):
                            slots.append(datetime.combine(today, datetime.min.time()) + timedelta(hours=hour))
                slots = [s for s in slots if s >= created.replace(second=0, microsecond=0)]
        except (ValueError, KeyError, TypeError):
            continue
        for slot in slots:
            if slot <= now < slot + grace:
                names = [data["members"][w]["name"] for w in str(t.get("who", "")).split(",")
                         if w in data["members"]]
                parts = []
                if due_day:
                    parts.append("Due " + due_day.strftime("%a %d %b") + (" " + t["dueTime"] if t.get("dueTime") else ""))
                parts.append(", ".join(names))
                yield ("todo|%s|%s" % (tid, slot.isoformat()), "To-do: " + t.get("title", ""),
                       " | ".join(p for p in parts if p) or "Open task")

def loop(get_data):
    try:
        with open(SENT, encoding="utf-8") as f:
            sent = json.load(f)
    except (OSError, ValueError):
        sent = {}
    while True:
        try:
            if os.path.exists(os.path.join(HERE, "ntfy.json")):
                cfg = settings()
                now = datetime.now()
                data = get_data()
                for key, title, message in list(due(data, now, cfg.get("minutes", 15))) + list(todo_due(data, now, cfg)):
                    if key not in sent:
                        publish(cfg, title, message)
                        sent[key] = now.date().isoformat()
                        old = (now.date() - timedelta(3)).isoformat()
                        sent = {k: v for k, v in sent.items() if v >= old}
                        with open(SENT, "w", encoding="utf-8") as f:
                            json.dump(sent, f)
        except Exception as err:
            print("Reminder:", type(err).__name__, err, flush=True)
        time.sleep(30)

def start(get_data):
    threading.Thread(target=loop, args=(get_data,), daemon=True).start()

if __name__ == "__main__":
    publish(settings(), "Family calendar", "Test reminder")
    print("Sent.")

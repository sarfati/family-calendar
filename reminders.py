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
                for key, title, message in due(get_data(), now, cfg.get("minutes", 15)):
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

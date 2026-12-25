"""Daily forecast for Ramat HaSharon from Open-Meteo (no account or key needed)."""
import json, threading, time, urllib.request

URL = ("https://api.open-meteo.com/v1/forecast?latitude=32.146&longitude=34.839"
       "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
       "&hourly=temperature_2m,weather_code,precipitation_probability"
       "&timezone=Asia%2FJerusalem&forecast_days=16")
current = {}  # date -> forecast; keeps the last good copy

def fetch():
    with urllib.request.urlopen(URL, timeout=30) as r:
        body = json.load(r)
    d, h = body["daily"], body["hourly"]
    days = {day: {"code": d["weather_code"][i],
                  "max": d["temperature_2m_max"][i],
                  "min": d["temperature_2m_min"][i],
                  "rain": d["precipitation_probability_max"][i]}
            for i, day in enumerate(d["time"])}
    for i, stamp in enumerate(h["time"]):  # "2026-12-12T14:00"
        day, clock = stamp.split("T")
        if day in days and h["temperature_2m"][i] is not None:
            days[day].setdefault("hours", []).append(
                [clock, h["weather_code"][i], h["temperature_2m"][i], h["precipitation_probability"][i]])
    return days

def loop():
    global current
    while True:
        try:
            current = fetch()
            wait = 3600
        except Exception as err:
            print("Weather:", type(err).__name__, flush=True)
            wait = 300
        time.sleep(wait)

def start():
    threading.Thread(target=loop, daemon=True).start()

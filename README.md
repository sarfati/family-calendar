# Family calendar

A weekly family calendar for a home network, built to run on old iPads (iOS 5+) and phones.
Python server (standard library only, plus two packages for calendar import) and one `index.html`.

Features: week view, family members with colors, filter by person, events with time, length,
location, several people and weekly/yearly repeats, edit or delete a single occurrence,
a shared to-do list, Google/Outlook import (read-only, via secret iCal links), Ramat HaSharon weather (daily + hourly,
from Open-Meteo), long-press a day to add an event there, a birthday countdown (yearly events or titles with "birthday"), and ntfy reminders 15 minutes before events.

## Run

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp feeds.json.example feeds.json      # your Google / Outlook iCal links
cp ntfy.json.example ntfy.json        # optional: ntfy reminders
.venv/bin/python server.py
```

Open `http://<server-ip>:8000`. Events and people are stored in `calendar-data.json`.

## Notes

- **No login.** Anyone who can reach port 8000 can read and change the calendar. Keep it on your
  home network or behind a VPN such as Tailscale. Do not expose it to the internet.
- `feeds.json` and `ntfy.json` contain secrets and are in `.gitignore`.
- Imported calendars are one-way: changes made here do not go back to Google or Outlook.
- Set the server's time zone correctly (`timedatectl`); reminders use its local time.
- ntfy: the publishing user needs write access to the topic. `python3 reminders.py` sends a test.
- Weather data by [Open-Meteo.com](https://open-meteo.com/) (non-commercial use). Location is set
  in `weather.py`.

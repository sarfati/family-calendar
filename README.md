# Family Calendar

A lightweight weekly family calendar designed for a home network, built to run smoothly on original iPad 1 (iOS 5.1.1+) wall displays as well as modern tablets, phones, and desktops.

The backend is a Python standard-library HTTP server (plus two packages for iCal feed import) and the frontend is a single self-contained `index.html` using strict ES5 JavaScript and iOS 5-compatible CSS.

## Features

- **Weekly calendar view** — 7-day grid on iPad/desktop and stacked day cards on phones; swipe left/right on touch screens to switch weeks.
- **Family members & filtering** — color-coded members with customizable colors, short names, and birthdays; filter the grid, "Up next" card, and to-dos by person.
- **Events & recurring schedules** — timed or all-day events with optional duration, location, multiple people, weekly repeats (with optional **Last occurrence** end date), and yearly repeats. Edit or delete a single occurrence or an entire recurring series.
- **Long-press quick add** — hold any empty spot in a day cell to create an event on that date.
- **Shared to-do list** — assign tasks to family members, set due dates/times, show open tasks inside day cells, highlight overdue items, and configure reminders (at due time, 15 min/1 hour before, daily, or every 1–4 hours).
- **Birthday countdown** — highlights upcoming yearly events or titles containing `"birthday"` / `"יום הולדת"` within the next 60 days.
- **Weather forecast** — daily high/low, rain chance, and 24-hour forecast strip powered by [Open-Meteo](https://open-meteo.com/) (configured for Ramat HaSharon in `weather.py`).
- **Google / Outlook import** — read-only sync from secret `.ics` calendar links every 15 minutes (or on demand via the sync button), with optional assignment to family members.
- **Push reminders** — sends [ntfy](https://ntfy.sh/) notifications before timed events and for due/recurring tasks.

## Requirements (Local Server)

Install the following on the machine running the calendar server:

1. **Python 3.7+** (uses `ThreadingHTTPServer` in `server.py` and `date.fromisoformat` in `reminders.py`).
2. **Python virtual environment & pip**
   - On **Debian / Ubuntu / Raspberry Pi OS**:
     ```bash
     sudo apt update && sudo apt install -y python3 python3-venv python3-pip
     ```
   - On **macOS**:
     ```bash
     brew install python3
     ```
3. **Python packages** (listed in `requirements.txt`, used by `feeds.py` for iCal import):
   - `icalendar`
   - `recurring-ical-events`
4. **Correct server time zone** — reminders and imported calendar times use the server's local time.
   - On Linux:
     ```bash
     sudo timedatectl set-timezone Asia/Jerusalem   # replace with your timezone
     ```
5. **Network access**:
   - Port `8000` reachable on your local network (allow it in your firewall if enabled, e.g., `sudo ufw allow 8000/tcp`).
   - Outbound internet access if you use Open-Meteo weather or Google/Outlook `.ics` feeds.
6. **Optional: ntfy** — only needed if you want push notifications for events and to-dos. You can use a self-hosted `ntfy` server or an `ntfy.sh` endpoint.

## Installation & Run

```bash
git clone https://github.com/sarfati/family-calendar.git
cd family-calendar

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Optional: configure Google / Outlook iCal links
cp feeds.json.example feeds.json

# Optional: configure ntfy push reminders
cp ntfy.json.example ntfy.json

.venv/bin/python server.py
```

Open `http://<server-ip>:8000` on your iPad, phone, or computer.

To add it as a full-screen app on an iPad, open the URL in Safari, tap the **Share** icon, and choose **Add to Home Screen**.

## Configuration

### External calendars (`feeds.json`)

Copy `feeds.json.example` to `feeds.json` and paste your private `.ics` links:

```json
[
  {"name": "Google", "url": "PASTE-GOOGLE-ICS-LINK-HERE"},
  {"name": "Outlook", "url": "PASTE-OUTLOOK-ICS-LINK-HERE"}
]
```

- Feeds refresh automatically every 15 minutes (`feeds.py`), or immediately with the sync button in the top bar.
- Imported calendars are **read-only**; edits made in the app are not sent back to Google or Outlook.
- Use **Manage** in the app to change a calendar's color or assign it to a family member.

### Push reminders (`ntfy.json`)

Copy `ntfy.json.example` to `ntfy.json`:

```json
{
  "url": "http://localhost:80",
  "topic": "family-calendar",
  "token": "",
  "minutes": 15,
  "todo_hours": [8, 22]
}
```

- `url` — base URL of your ntfy server (e.g. `http://localhost:80` or `https://ntfy.sh`).
- `topic` — ntfy topic name (the publishing user needs write access to this topic).
- `token` — optional bearer token if your ntfy server requires authentication.
- `minutes` — how many minutes before a timed event to send a reminder (default: `15`).
- `todo_hours` — `[start_hour, end_hour]` window for hourly to-do reminders (default: `[8, 22]`).

Send a test notification with:

```bash
.venv/bin/python reminders.py
```

### Weather location (`weather.py`)

Edit `latitude`, `longitude`, and `timezone` in `URL` inside `weather.py` to change the forecast location (default is Ramat HaSharon, `Asia/Jerusalem`). Weather refreshes every hour (or retries every 5 minutes on error).

## Running as a Service (Linux / systemd)

To keep the calendar running automatically on boot, create `/etc/systemd/system/family-calendar.service`:

```ini
[Unit]
Description=Family Calendar Server
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=/path/to/family-calendar
ExecStart=/path/to/family-calendar/.venv/bin/python server.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Then enable and start it:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now family-calendar
```

## Project Structure

| File | Purpose |
| --- | --- |
| `server.py` | HTTP server on port `8000`, serves `index.html` and `/data` / `/sync` APIs |
| `index.html` | Single-file frontend UI (iPad 1 / iOS 5+ compatible ES5 & CSS) |
| `feeds.py` | Background iCal feed fetcher and merger |
| `weather.py` | Hourly Open-Meteo weather fetcher |
| `reminders.py` | Background ntfy reminder scheduler for events and to-dos |
| `requirements.txt` | Python dependencies (`icalendar`, `recurring-ical-events`) |
| `calendar-data.json` | Auto-created data store for events, people, and to-dos |
| `reminders-sent.json` | Auto-created log of already-sent notifications |

## Notes & Security

- **No authentication.** Anyone who can reach port `8000` can read and edit the calendar. Keep it on your home network or behind a VPN such as Tailscale — do not expose it directly to the public internet.
- `feeds.json` and `ntfy.json` contain secrets and are ignored by Git (`.gitignore`).
- Weather data provided by [Open-Meteo.com](https://open-meteo.com/) (non-commercial use).

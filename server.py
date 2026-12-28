#!/usr/bin/env python3
"""Family calendar server for your home network. Run: python3 server.py"""
import json, os, threading
import feeds
import reminders
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "calendar-data.json")
LOCK = threading.Lock()

def load():
    data = {"events": {}, "members": {}}
    if os.path.exists(DATA):
        with open(DATA, encoding="utf-8") as f:
            data.update(json.load(f))
    data.setdefault("todos", {})
    return data

class Handler(BaseHTTPRequestHandler):
    def send(self, body, kind="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                self.send(f.read(), "text/html")
        elif path == "/data":
            with LOCK:
                self.send(json.dumps(feeds.merge(load())).encode())
        elif path == "/feeds":
            self.send(json.dumps({"feeds": feeds.list_feeds()}).encode())
        else:
            self.send_error(404)

    def do_POST(self):
        # Requiring JSON stops other websites from silently posting here
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            return self.send_error(400)
        if self.path == "/sync":
            failed = feeds.sync()
            with LOCK:
                data = feeds.merge(load())
            return self.send(json.dumps({"failed": failed, "data": data}).encode())
        if self.path == "/feeds":
            try:
                size = int(self.headers["Content-Length"])
                if size > 10000:
                    raise ValueError("Request too large")
                req = json.loads(self.rfile.read(size))
                op = req.get("op")
                if op == "add":
                    feeds.add_feed(req.get("name", ""), req.get("url", ""))
                elif op == "del":
                    feeds.remove_feed(req.get("name", ""))
                else:
                    raise ValueError("Unknown operation")
                failed = feeds.sync()
                with LOCK:
                    data = feeds.merge(load())
                return self.send(json.dumps({"feeds": feeds.list_feeds(), "failed": failed, "data": data}).encode())
            except (ValueError, KeyError, TypeError) as err:
                body = json.dumps({"error": str(err) or "Invalid request"}).encode()
                self.send_response(400)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return self.wfile.write(body)
        if self.path != "/data":
            return self.send_error(400)
        try:
            size = int(self.headers["Content-Length"])
            if size > 10000:
                raise ValueError
            req = json.loads(self.rfile.read(size))
            with LOCK:
                data = load()
                items = data[req["col"]]
                if req["op"] == "add":
                    items[req["id"]] = req["value"]
                else:
                    items.pop(req["id"], None)
                with open(DATA + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(data, f)
                os.replace(DATA + ".tmp", DATA)
                self.send(json.dumps(feeds.merge(data)).encode())
        except (ValueError, KeyError, TypeError):
            self.send_error(400)

    def log_message(self, *args):
        pass

feeds.start()
def snapshot():
    with LOCK:
        return feeds.merge(load())
reminders.start(snapshot)
print("Family calendar running on port 8000. Press Ctrl+C to stop.")
ThreadingHTTPServer(("", 8000), Handler).serve_forever()

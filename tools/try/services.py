"""Plays Kurswaage and the group chat on this computer, for trying tally out.

Rates are made up and the same every time for a given day. What would have gone
to the chat is added to work/chat.txt, each question about rates to work/rates.txt.
"""

import json
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

WORK = Path(__file__).resolve().parent / "work"
KEY = "made-up-rates-key"
TOKEN = "made-up-chat-token"
PORT = 8765


def rates_for(day):
    return {"CHF": round(0.90 + day.day % 10 / 100, 2),
            "GBP": round(0.80 + day.day % 7 / 100, 2),
            "SEK": round(11 + day.day % 5 / 10, 1),
            "USD": 1.1}


def note(name, line):
    WORK.mkdir(exist_ok=True)
    with open(WORK / name, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


class Handler(BaseHTTPRequestHandler):
    def answer(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def unknown(self):
        print(f"!!! UNKNOWN REQUEST: {self.command} {self.path}", flush=True)
        self.answer(404, {"error": "the stand-in does not know this"})

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/":
            return self.answer(200, {"ready": True})
        if url.path != "/v1/daily":
            return self.unknown()
        query = parse_qs(url.query)
        day = query.get("date", [""])[0]
        base = query.get("base", [""])[0]
        if self.headers.get("X-Api-Key") != KEY:
            return self.answer(401, {"error": "wrong key"})
        if base != "EUR":
            return self.unknown()
        note("rates.txt", day)
        self.answer(200, {"rates": rates_for(date.fromisoformat(day))})

    def do_POST(self):
        if self.path != "/chat":
            return self.unknown()
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self.answer(401, {"error": "wrong token"})
        note("chat.txt", json.loads(body)["text"] + "\n---")
        self.answer(200, {"ok": True})


if __name__ == "__main__":
    print(f"stand-ins on http://127.0.0.1:{PORT}/", flush=True)
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

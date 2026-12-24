"""The Approval Desk web server. Run it with:  python -m desk.server

It uses only Python's built-in web server, so nothing needs installing, and
it listens on this computer only (127.0.0.1), so nobody else can reach it.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from assistant import crm
from desk.store import CaseStore

PAGE = Path(__file__).with_name("page.html")
# Every case is saved here, so a refresh or a restart lands on the same case.
# The file is listed in .gitignore: it holds demo data only.
STORE = CaseStore(Path(__file__).with_name("cases.json"))


def submit(body: dict) -> dict:
    """A visitor sends a chat message: save the case, run the assistant once, report what waits."""
    customer_id = body.get("customer_id") or None
    if customer_id is not None and customer_id not in crm.ACCOUNTS:
        raise ValueError("unknown customer")
    return STORE.create(str(body.get("message", ""))[:4000], customer_id)


def decide(body: dict) -> dict:
    """The manager clicks Approve or Reject once on a waiting action. A second click returns the saved result."""
    return STORE.decide(str(body.get("case_id", "")), str(body.get("key", "")), bool(body.get("approved")))


ROUTES = {"/api/submit": submit, "/api/decide": decide}


class Desk(BaseHTTPRequestHandler):
    def _send(self, status: int, content_type: str, data: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        url = urlparse(self.path)
        if url.path == "/":
            self._send(200, "text/html; charset=utf-8", PAGE.read_bytes())
        elif url.path == "/api/customers":
            names = {key: record["company"] for key, record in crm.ACCOUNTS.items()}
            self._send(200, "application/json", json.dumps(names).encode())
        elif url.path == "/api/case":
            # A refresh only reads the saved case. It never runs the assistant.
            case = STORE.view(parse_qs(url.query).get("id", [""])[0])
            if case is None:
                self._send(404, "application/json", b'{"error": "unknown case"}')
            else:
                self._send(200, "application/json", json.dumps(case).encode())
        else:
            self._send(404, "text/plain", b"Not found")

    def do_POST(self) -> None:
        route = ROUTES.get(self.path)
        if route is None:
            self._send(404, "text/plain", b"Not found")
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(min(length, 20000)) or b"{}")
            reply = route(body if isinstance(body, dict) else {})
        except (ValueError, KeyError) as problem:
            self._send(400, "application/json", json.dumps({"error": str(problem)}).encode())
            return
        self._send(200, "application/json", json.dumps(reply).encode())

    def log_message(self, *args) -> None:  # keep the terminal quiet
        pass


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8765), Desk)
    print("Approval Desk is running at http://127.0.0.1:8765  (press Ctrl+C to stop)")
    server.serve_forever()

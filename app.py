"""Loopback-only demo server for the synthetic scorecard."""
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json

from claim_model import classify
from llm_claim import interpret
from scorecard import Requirements, Witness, evaluate, read_claim

HERE = Path(__file__).resolve().parent
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "application/javascript"),
          "/style.css": ("style.css", "text/css"), "/example.json": ("example.json", "application/json")}


def score(data):
    spec, witness = data["expected"], data["witness"]
    claim = data["claim"]
    fields = [claim, spec["filename"], witness["filename"], witness["origin"], witness["csv_text"]]
    if not all(isinstance(v, str) for v in fields) or not 1 <= len(claim.strip()) <= 1200:
        raise ValueError("Enter a synthetic claim between 1 and 1,200 characters.")
    columns = spec["columns"]
    if (not isinstance(columns, list) or not 1 <= len(columns) <= 30
            or not all(isinstance(c, str) and 0 < len(c) <= 80 for c in columns)
            or type(spec["row_count"]) is not int
            or not 0 <= spec["row_count"] <= 1000
            or max(len(spec["filename"]), len(witness["filename"])) > 160):
        raise ValueError("Check filename, row count and column settings.")
    mode = data.get("mode", "model")
    interpreters = {"rules": read_claim, "model": classify, "llm": interpret}
    if not isinstance(mode, str) or mode not in interpreters:
        raise ValueError("Choose a supported interpreter.")
    assessment = interpreters[mode](claim)
    return asdict(evaluate(Requirements(spec["filename"], tuple(columns), spec["row_count"]),
                           Witness(**witness), assessment))


class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, status, kind, body):
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, data):
        self.send_bytes(status, "application/json", json.dumps(data).encode())

    def do_GET(self):
        if self.path not in ASSETS:
            return self.send_error(404)
        filename, kind = ASSETS[self.path]
        self.send_bytes(200, kind, (HERE / filename).read_bytes())

    def do_POST(self):
        if self.path != "/evaluate":
            return self.send_error(404)
        allowed_hosts = {f"localhost:{self.server.server_port}", f"127.0.0.1:{self.server.server_port}"}
        host = self.headers.get("Host")
        if host not in allowed_hosts or self.headers.get("Origin") not in {None, f"http://{host}"}:
            return self.send_json(403, {"error": "Cross-origin requests are not allowed."})
        if self.headers.get_content_type() != "application/json":
            return self.send_json(415, {"error": "Expected JSON."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 120_000:
                return self.send_json(413, {"error": "Request is empty or too large."})
            result = score(json.loads(self.rfile.read(length)))
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            detail = str(exc) if type(exc) is ValueError else "Invalid case. Check claim, requirements and evidence."
            return self.send_json(400, {"error": detail})
        self.send_json(200, result)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        print("Open http://127.0.0.1:8765  |  Ctrl+C to stop", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

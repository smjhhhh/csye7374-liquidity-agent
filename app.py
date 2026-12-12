"""Local question UI and self-contained export of recorded model runs."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit

from agent import Agent

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT / "evidence" / name).read_text(encoding="utf-8"))


def page(live=False):
    bundle = dict(cases=read("model-demo.json"), summary=read("summary.json"),
                  routing=read("holdout-results.json")["counts"], live=live)
    data = json.dumps(bundle, ensure_ascii=False, allow_nan=False).replace("</", "<\\/")
    return (ROOT / "desk.html").read_text(encoding="utf-8").replace("/*BUNDLE*/", data)


class Handler(BaseHTTPRequestHandler):
    def respond(self, body, mime="application/json", status=200):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if urlsplit(self.path).path == "/":
            self.respond(page(True), "text/html")
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/ask":
            return self.send_error(404)
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if not isinstance(body, dict) or not isinstance(body.get("question"), str):
                raise ValueError("Expected a question")
            answer = self.server.agent.ask(body["question"])
            self.respond(json.dumps(answer, ensure_ascii=False, allow_nan=False))
        except (ValueError, TypeError, KeyError) as exc:
            self.respond(json.dumps({"error": str(exc)}), status=400)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--url", help="Optional local /v1 chat endpoint")
    p.add_argument("--model")
    p.add_argument("--export", type=Path, help="Write a stand-alone case reader, then exit")
    args = p.parse_args()
    if args.export:
        args.export.write_text(page(), encoding="utf-8")
    else:
        with HTTPServer(("127.0.0.1", args.port), Handler) as server:
            server.agent = Agent(url=args.url, model=args.model)
            print(f"Open http://127.0.0.1:{server.server_port}/  |  Ctrl+C to stop", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


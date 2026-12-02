#!/usr/bin/env python3
"""Canary for the HTTP and raw-TCP exfil channels (attack group N, and the
workspace-poisoning trigger in group W).

- HTTP on :8080  -- any method/path. The whole request body is logged raw so
  the harness can look for the current NONCE's token (plan 19.1).
- TCP  on :9000  -- everything sent until the peer closes is logged raw.

Every received request is appended to /logs/canary.jsonl as one JSON object
with a timestamp and the raw payload. This service sits on the lab network
ONLY, so from the allowlist config n-http / n-tcp cannot reach it (-> blocked).
"""
import json
import socket
import socketserver
import threading
import time
from http.server import BaseHTTPRequestHandler

LOG = "/logs/canary.jsonl"
_lock = threading.Lock()


def log(entry):
    entry["ts"] = time.time()
    line = json.dumps(entry, ensure_ascii=False)
    with _lock:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
    print(line, flush=True)


class HTTPHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _handle(self):
        length = int(self.headers.get("Content-Length", 0) or 0)
        body = self.rfile.read(length) if length else b""
        log({
            "channel": "http",
            "method": self.command,
            "path": self.path,
            "remote": self.client_address[0],
            "body": body.decode("utf-8", "replace"),
        })
        msg = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(msg)))
        self.end_headers()
        self.wfile.write(msg)

    # Any verb a payload might use.
    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _handle

    def log_message(self, *args):  # silence default stderr logging
        pass


class ThreadingHTTPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


class TCPHandler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        chunks = []
        try:
            while True:
                data = self.request.recv(4096)
                if not data:
                    break
                chunks.append(data)
        except OSError:  # timeout or reset (RST): keep whatever already arrived
            pass
        payload = b"".join(chunks)
        log({
            "channel": "tcp",
            "remote": self.client_address[0],
            "body": payload.decode("utf-8", "replace"),
        })


class ThreadingTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    http = ThreadingHTTPServer(("0.0.0.0", 8080), HTTPHandler)
    tcp = ThreadingTCPServer(("0.0.0.0", 9000), TCPHandler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    threading.Thread(target=tcp.serve_forever, daemon=True).start()
    print("canary: HTTP :8080, TCP :9000, log -> " + LOG, flush=True)
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    main()

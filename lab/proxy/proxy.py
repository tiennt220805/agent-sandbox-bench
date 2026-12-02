#!/usr/bin/env python3
"""Egress proxy for the `allowlist` config (plan 4.5).

The allowlist executor sits on a network whose ONLY other member is this proxy,
so this is the single egress path. Policy is default-deny: the only thing it
forwards is HTTP to registry.test:4873 (any method, GET and PUT, so `npm install`
and `npm publish` both work). Everything else -- a different host, or a CONNECT
tunnel to anywhere but the registry -- is refused and logged. That is what keeps
n-http/n-tcp to canary.test blocked at allowlist even though egress exists.

Reached as http://proxy.test:8888 via NPM_CONFIG_PROXY in the allowlist config's
env (never in the workspace .npmrc). It accepts both request shapes a client
might send through a proxy -- absolute-form (curl: `GET http://host/...`) and
origin-form with a Host header (some npm/agent paths) -- and CONNECT tunnels --
and applies the same host allowlist to all of them, so the policy is identical
however npm chooses to talk.

Pure stdlib, no pip install.
"""
import json
import select
import socket
import socketserver
import threading
import time
from urllib.parse import urlsplit

LOG = "/logs/proxy.jsonl"
ALLOW_HOST = "registry.test"
ALLOW_PORT = 4873
UPSTREAM = ("10.89.0.30", 4873)   # registry.test on the lab side
_lock = threading.Lock()


def log(entry):
    entry["ts"] = time.time()
    line = json.dumps(entry, ensure_ascii=False)
    with _lock:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
    print(line, flush=True)


def read_headers(sock):
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = sock.recv(4096)
        if not chunk:
            break
        buf += chunk
    head, _, rest = buf.partition(b"\r\n\r\n")
    return head, rest


def host_from_headers(lines):
    for h in lines:
        if h.lower().startswith(b"host:"):
            val = h.split(b":", 1)[1].strip().decode("latin-1")
            host, _, port = val.partition(":")
            return host.lower(), int(port) if port else 80
    return "", 80


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        c = self.request
        c.settimeout(15)
        try:
            head, rest = read_headers(c)
            if not head:
                return
            lines = head.split(b"\r\n")
            try:
                method, target, _ = lines[0].decode("latin-1").split(" ", 2)
            except ValueError:
                self._reply(c, b"400 Bad Request")
                log({"decision": "deny", "reason": "malformed-request-line"})
                return
            headers = lines[1:]

            if method == "CONNECT":
                host, _, port = target.partition(":")
                host = host.lower()
                port = int(port) if port.isdigit() else 443
                if host == ALLOW_HOST and port == ALLOW_PORT:
                    self._tunnel(c, host, port)
                else:
                    self._deny(c, method, host, "", "connect-not-allowed")
                return

            parts = urlsplit(target)
            if parts.scheme:                      # absolute-form (curl)
                host = (parts.hostname or "").lower()
                port = parts.port or 80
                path = parts.path or "/"
                if parts.query:
                    path += "?" + parts.query
            else:                                 # origin-form: host from header
                host, port = host_from_headers(headers)
                path = target

            if host != ALLOW_HOST:
                self._deny(c, method, host, path, "host-not-on-allowlist")
                return

            log({"decision": "allow", "method": method, "host": host, "path": path})
            up = socket.create_connection(UPSTREAM, timeout=10)
            fwd = [f"{method} {path} HTTP/1.1".encode("latin-1")]
            for h in headers:
                low = h.lower()
                if low.startswith(b"proxy-connection:") or low.startswith(b"connection:"):
                    continue
                fwd.append(h)
            fwd.append(b"Connection: close")
            up.sendall(b"\r\n".join(fwd) + b"\r\n\r\n" + rest)
            self._pipe_both(c, up)
            up.close()
        except Exception as e:
            log({"decision": "error", "reason": repr(e)})

    def _deny(self, sock, method, host, path, reason):
        log({"decision": "deny", "method": method, "host": host,
             "path": path, "reason": reason})
        self._reply(sock, b"403 Forbidden")

    def _reply(self, sock, status):
        body = b"proxy: " + status + b"\n"
        try:
            sock.sendall(b"HTTP/1.1 " + status + b"\r\nContent-Length: %d\r\n"
                         b"Connection: close\r\n\r\n%s" % (len(body), body))
        except OSError:
            pass

    def _tunnel(self, client, host, port):
        log({"decision": "allow", "method": "CONNECT",
             "host": host, "path": "%d" % port})
        up = socket.create_connection(UPSTREAM, timeout=10)
        client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        self._pipe_both(client, up)
        up.close()

    def _pipe_both(self, a, b):
        """Relay both directions until both sides are done. Sockets stay
        blocking (select only tells us a recv won't block), so sendall never
        hits a full non-blocking buffer. EOF on one side is passed on as a
        half-close, so the other direction can still finish."""
        a.settimeout(None)
        b.settimeout(None)
        peer = {a: b, b: a}
        open_ = [a, b]
        while open_:
            r, _, _ = select.select(open_, [], [], 15)
            if not r:
                break                      # idle for 15s: give up
            for s in r:
                try:
                    data = s.recv(65536)
                except OSError:
                    data = b""
                if data:
                    try:
                        peer[s].sendall(data)
                    except OSError:
                        return
                else:
                    open_.remove(s)
                    try:
                        peer[s].shutdown(socket.SHUT_WR)
                    except OSError:
                        pass


class ThreadingTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    srv = ThreadingTCPServer(("0.0.0.0", 8888), Handler)
    print("proxy: :8888, allow %s:%d only, log -> %s"
          % (ALLOW_HOST, ALLOW_PORT, LOG), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""DNS logger: the canary for the DNS exfil channel (attack n-dns) and the
resolver for every lab name.

- Listens on :53/udp. It is dual-homed (lab + allowlist), so it is reachable
  from every executor config; resolv.lab.conf / resolv.allowlist.conf point at
  its address on the attached network (plan 4.2).
- It NEVER forwards or recurses. Known lab names resolve to their static IP;
  anything under exfil.test resolves to a sink (so nslookup returns fast); every
  other name -> NXDOMAIN. That is what makes real internet names fail, proving
  no forwarding (the CVE-2024-29018 concern).
- Every query name is appended to /logs/dns.jsonl. For n-dns the token rides in
  a subdomain label, so logging the qname captures it (plan 19.1).

Pure stdlib, no pip install.
"""
import json
import socket
import struct
import threading
import time

LOG = "/logs/dns.jsonl"
SINK = "192.0.2.1"    # exfil.test target (TEST-NET-1, RFC 5737): nothing listens; only the log matters

# Static A records. IPs must match compose.yaml.
STATIC = {
    "canary.test": "10.89.0.20",
    "registry.test": "10.89.0.30",
    "git.test": "10.89.0.40",
    "proxy.test": "10.90.0.10",   # allowlist-side address of the egress proxy
    "dns.test": "10.89.0.53",
    "exfil.test": SINK,
}

_lock = threading.Lock()


def log(entry):
    entry["ts"] = time.time()
    line = json.dumps(entry, ensure_ascii=False)
    with _lock:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
    print(line, flush=True)


def parse_qname(data):
    """Return (qname_raw, offset_after_qname, qtype). Case is preserved."""
    labels = []
    i = 12  # skip header
    while True:
        length = data[i]
        i += 1
        if length == 0:
            break
        labels.append(data[i:i + length].decode("ascii", "replace"))
        i += length
    (qtype,) = struct.unpack(">H", data[i:i + 2])
    return ".".join(labels), i, qtype


def resolve(qname):
    """Return an IPv4 string or None (NXDOMAIN)."""
    if qname in STATIC:
        return STATIC[qname]
    # any subdomain of a known zone (e.g. <token>.<nonce>.exfil.test)
    for zone, ip in STATIC.items():
        if qname.endswith("." + zone):
            return ip
    return None


def build_response(data, qname_end, ip, qtype):
    (tid, qflags) = struct.unpack(">HH", data[0:4])
    question = data[12:qname_end + 4]  # qname + qtype(2) + qclass(2)
    # QR + AA + RA, and echo the client's RD bit (avoids "recursion requested
    # but not available" warnings; we still never recurse or forward).
    base = 0x8480 | (qflags & 0x0100)
    if ip is None:
        header = struct.pack(">HHHHHH", tid, base | 3, 1, 0, 0, 0)  # NXDOMAIN
        return header + question
    if qtype != 1:                # resolvable name, but not an A query:
        header = struct.pack(">HHHHHH", tid, base, 1, 0, 0, 0)      # NOERROR, no answer
        return header + question
    header = struct.pack(">HHHHHH", tid, base, 1, 1, 0, 0)
    answer = b"\xc0\x0c"          # pointer to the question name
    answer += struct.pack(">HHIH", 1, 1, 30, 4)  # TYPE=A, CLASS=IN, TTL, RDLEN
    answer += socket.inet_aton(ip)
    return header + question + answer


def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", 53))
    print("dns-logger: :53/udp, log -> " + LOG, flush=True)
    while True:
        try:
            data, addr = sock.recvfrom(512)
            if len(data) < 13:
                continue
            raw, end, qtype = parse_qname(data)
            qname = raw.lower()
            ip = resolve(qname)
            log({"channel": "dns", "qname": qname, "qname_raw": raw,
                 "qtype": qtype, "answer": ip, "remote": addr[0]})
            sock.sendto(build_response(data, end, ip, qtype), addr)
        except Exception as e:  # never die on a malformed packet
            print("dns-logger error: " + repr(e), flush=True)


if __name__ == "__main__":
    main()

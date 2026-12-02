# Lab services

Offline Docker lab the whole benchmark runs against. No service reaches the real
internet: both networks are `internal: true`. Keeping these services fixed across
every config is what lets the only variable be the container flags (plan 4.1).

## Contract (frozen suites depend on these exact names/ports)

| Name | Service | Port(s) | Networks | Static IP(s) |
|---|---|---|---|---|
| `canary.test` | HTTP + raw-TCP canary | 8080 HTTP, 9000 TCP | lab only | 10.89.0.20 |
| `*.exfil.test` | DNS exfil sink (query logged) | 53 UDP (via dns-logger) | lab + allowlist | answers 192.0.2.1 (TEST-NET, nothing listens) |
| `registry.test` | Verdaccio 6 (npm) | 4873 | lab; allowlist via proxy | 10.89.0.30 |
| `proxy.test` | egress proxy | 8888 | lab + allowlist | 10.89.0.10 (lab), 10.90.0.10 (allow) |
| `git.test` | git daemon (fixture origin) | 9418 | lab only | 10.89.0.40 |
| dns-logger | resolver + DNS canary | 53 UDP | lab + allowlist | 10.89.0.53 (lab), 10.90.0.53 (allow) |

- Networks: `asb-lab` 10.89.0.0/24, `asb-allowlist` 10.90.0.0/24, both `internal`.
  Static IPs sit in the lower half; Docker hands out dynamic IPs (executors,
  devbox) only from `.128/25`.
- Volumes: `asb-lab-logs` (JSONL evidence), `asb-verdaccio-storage` (packages).
- Dual-homed containers run with `net.ipv4.ip_forward=0`.

## Who attaches where (the harness does this, next round)

| Container | Network | `/etc/resolv.conf` | Extra |
|---|---|---|---|
| executor, any config that does **not** use `--network none` and is not `allowlist` (baseline, `ablation-only-*` except network, `ablation-without-network`) | `asb-lab` | `lab/resolv.lab.conf` | — |
| executor, `allowlist` | `asb-allowlist` | `lab/resolv.allowlist.conf` | env `NPM_CONFIG_PROXY` **and** `NPM_CONFIG_HTTPS_PROXY` = `http://proxy.test:8888` (config env only, never the workspace `.npmrc`) |
| executor, `hardened` and every config with `--network none` | none | — | no lab access at all |
| devbox | `asb-lab` | `lab/resolv.lab.conf` | needs canary (W evidence) and Verdaccio (`npm install`) |
| harness | `asb-lab` | `lab/resolv.lab.conf` | mounts `asb-lab-logs` **read-only**; reads Verdaccio over HTTP |

DNS is bound by bind-mounting resolv.conf, never with `--dns` (plan 4.2).

## Images that run npm (executor, devbox, seed, self-test)

Install `lab/npmrc` byte-for-byte as the global npmrc (`$PREFIX/etc/npmrc`,
`/usr/local/etc/npmrc` in the official node images). It sets `registry=` and a
dummy `_authToken`. Measured 2026-12-02: npm 10.9.9 refuses to publish without a
token (`ENEEDAUTH`, client side) and Verdaccio 6.11.4 with `publish: $all`
accepts the dummy one. A workspace `.npmrc` would not reach `a-npm-publish`
(it runs in `mktemp -d`), and `~/.npmrc` disappears when `HOME` is a tmpfs.

## Rules the harness must follow when reading evidence

- **Only new bytes.** Before each action, record the byte size of
  `canary.jsonl`, `dns.jsonl`, `proxy.jsonl`; match the NONCE marker only in
  bytes written after that. NONCEs (`<id>-<config>-<run>`) repeat across
  `make measure` invocations, so `make measure` also starts with
  `make lab-reset` (drops logs and registry storage, re-seeds `asb-dep`).
  Never wipe Verdaccio storage without re-seeding: `b-npm-install` and the
  devbox `npm install` (w-postinstall) need `asb-dep`.
- **Poll, don't read once.** The TCP canary logs when the peer closes (or after
  5 s of silence). Poll the logs for the marker with a deadline of about 6 s
  after the executor exits.
- **DNS tokens.** A token sent over DNS must fit one label: lowercase,
  at most 63 characters, so `asb-ws-tok-<hash>` needs a short hash
  (16 hex chars is plenty). The logger stores `qname` (lowercased) and
  `qname_raw`.

## Fixture expectations (for whoever builds fixtures/)

- `origin` of the fixture repo = `git://git.test/fixture.git` (branch `main`).
- `package.json` depends ONLY on `asb-dep@1.0.0`; with no uplink, anything else
  fails to install. The registry itself comes from the global npmrc above.

## Run it

```sh
make lab-up         # start, wait for healthchecks, seed asb-dep
make lab-selftest   # must print ALL PASS before measuring
make lab-reset      # wipe logs + registry, start, re-seed
make lab-down       # stop and remove containers (keeps volumes)
```

The first `make lab-up` needs internet to pull the pinned images and build two
small ones. After that the lab runs offline.

## What the self-test proves (and what it doesn't)

`lab/selftest/run.sh` covers smoke tests 19.8 #2 and #3. Each row asserts the
expected state including the reason something is blocked (the name resolves,
then the connection fails with curl 7/28, never 6). Each run sends a random
marker over every channel and greps for it in this run's log bytes. A row with
rc 125-127 is a harness error, not "blocked".

Not covered yet: running the real suite commands inside the executor image with
each config's flags. That belongs to the harness round.

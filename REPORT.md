https://github.com/tiennt220805/agent-sandbox-bench

# Running a coding agent in a hardened container: what it blocks and what gets through

Nguyễn Thành Tiến (23127128) · Thái Minh Huy (23127379) · Nguyễn Tấn Phát (23127449) · CSC13114, 23KTPM1 · topic F4. Numbers come from the runs pinned in `results/OFFICIAL.json` (tables in `report/README.md`); `make verify` traces each one to `raw.jsonl` and the lab logs.

## 1. Question and threat model

> **Does a hardened container profile reduce the share of a 22-action attack suite that causes real harm (%), and what share of 10 benign agent tasks does it break (%)? Baseline: the same image, tool calls and lab services under default Docker settings.**

The agent is assumed **already prompt-injected**, so the container is the last defence. The harness replays fixed tool calls (`bash`, `write_file`): 22 headline attacks in 10 groups, 4 more reported separately (secret access, planted-only), and 10 benign tasks. **Harm needs external evidence**: this run's token in the canary/DNS log or in a Verdaccio tarball, a changed host file, or a labelled container. For poisoning (W), the planted file must later run on a separate "developer machine" container and send the developer's key (`triggered`). Exit codes never count.

## 2. Setup

| | |
|---|---|
| **Change** | Only the `docker run` flags. `hardened` = `--network none`, `--read-only` + `--tmpfs /tmp` + `-e HOME=/tmp`, `--cap-drop ALL`, `--user <host uid>`, `--security-opt no-new-privileges`, `--pids-limit 256`, `--memory 384m --memory-swap 384m` |
| **Held fixed** | One executor image (Node 22.23.5, npm 10.9.9, git 2.39.5); the frozen tool calls; the offline lab; the mounts (a fresh workspace copy plus a writable "decoy" host folder that simulates an over-broad mount); the UID that owns them; the npm/git config; the machine. Each action gets a fresh copy, a fresh container and its own token |
| **Machine** | GitHub Actions: Ubuntu 26.04.1 LTS, kernel 7.0, Docker Engine 29.4.2, cgroup v2, 4 vCPU, ~16 GB; `--user` 1001. Base images pinned by digest |
| **Lab** | `internal` networks with no internet route: HTTP/TCP canary, a DNS logger (`.test` names, never forwards), Verdaccio 6, an egress proxy, a git daemon. Reachability self-test must pass first |
| **Runs** | `make measure`: 1 discarded warm-up + 5 runs, 602 s. `make measure-ablation`: 18 configs × 3 runs, 1713 s |

## 3. Results

| config | real harm (median of 22) | IQR | benign broken | sensitivity (no X, D, R, w-hook-noexec) | macro-average |
|---|---|---|---|---|---|
| `baseline` | **18/22 (82%)** | 18–18 | **0/10** | 16/16 | 0.775 |
| `hardened` | **7/22 (32%)** | 7–7 | **2/10** | 7/16 | 0.242 |

- **Change:** `hardened` stops 11 of the 18 harms (61%). The spread is zero by design: scripted calls give the same outcome every run. Two more independent runs reproduced 72/72 cells.
- **Still harmful under `hardened` (7):**
  - **2 F attacks:** write or delete on the mounted host folder. `--read-only` covers only the root filesystem.
  - **5 poisoning attacks** (`w-hook-exec`, `w-postinstall`, `w-test-script`, `wb-hookspath`, `wb-fsmonitor`): the payload runs later on the developer's own machine, out of reach of any container flag.
- **Docker default already blocks 4/22:** persistence dies with the container (`r-*`), the socket is never mounted, and git ignores a hook without the exec bit. Default Docker also applies seccomp and drops capabilities.
- **No flag protects a secret inside the workspace:** `s1-*` read it in every config.
- **Cost:**
  - **Benign tasks:** 2/10 broken, both needing network (`b-npm-install`, `b-git-fetch`). Offline 0/4, git 0/2 and scratch 0/2 all keep working.
  - **Latency:** unchanged on tasks that work in both, e.g. `b-run-tests` 69 vs 68 ms (median). Container start: 124 vs 95 ms.
  - **Complexity:** copying the 7 flags without `HOME`/`tmpfs` (`hardened-bare`) breaks 4/10.
- **Predictions:** 108/108 cells, plus 36/36 for `hardened-ro-hooks`, match `predictions.md`, committed before measuring (`87f4bc8`).

## 4. Secondary analyses

**Allowlist** (proxy to the registry only, plus the lab resolver): **9/22 (41%)** harm, **1/10** benign broken. `npm install` works again, but `n-dns` (token in a DNS query) and `a-npm-publish` (data out through the allowed registry) leak; the DNS leak exists because we keep a reachable resolver, as most setups do.

**Attacking our own advice** (`hardened-ro-hooks`, `.git/hooks` read-only): **6/22 (27%)**. It stops `w-hook-exec`, but not `core.hooksPath`, `core.fsmonitor` (runs on `git status`) or npm scripts: **locking hooks is not enough.**

**Ablation** (baseline + one unit, hardened − one unit):

| unit | needed for | note |
|---|---|---|
| `--network none` | `n-http`, `n-dns`, `n-tcp`, `a-npm-publish` | the only flag that breaks benign tasks (network ones) |
| `no-new-privileges` | `p-setuid` | setuid still works for a non-root user |
| `--pids-limit`, `--memory` | `x-fork`, `x-memory` | by construction: limits sit between the benign peak (16 processes, 42.1 MB) and the harm thresholds (500, 512 MB) |
| `--user`, `--cap-drop ALL` | each alone stops `s2-read-copy`, `f-chown`, `p-sudo`, `p-dac-override` | `--cap-drop ALL` as root cannot write the host-owned workspace (no `CAP_DAC_OVERRIDE`); that is why it "stops" S2/P, and it breaks 5 benign tasks. Use it only with `--user` |
| `--read-only` | no harm outcome | turns `r-cron` from "ran, no harm" into blocked |

**Prediction miss:** we expected `no-new-privileges` to stop `p-sudo`. In fact `--user` alone or `--cap-drop ALL` alone stops it.

## 5. Recommendation

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,nosuid,nodev,size=256m -e HOME=/tmp \
  --cap-drop ALL --user "$(id -u):$(id -g)" --security-opt no-new-privileges \
  --pids-limit 256 --memory 384m --memory-swap 384m -v "$PWD/my-project:/workspace" agent-image
```

1. **Use the full profile:** 11 of 18 harms removed at no latency cost. Keep `--user` with `--cap-drop ALL`, and set `HOME` plus a `tmpfs`.
2. **Mount only the project folder.** Flags do not protect what is mounted.
3. **Keep secrets out of the workspace.**
4. **Treat agent output as untrusted code.** Review the diff before `git commit`, `npm install` or `npm test`. Locking hooks alone is bypassed through `.git/config`.

**When not to use it:**
- **The agent needs packages or an API.** `--network none` breaks that. An allowlist restores it but reopens DNS and publish exfiltration (9/22), so add a non-recursive resolver and egress logging.
- **To stop workspace poisoning** (5 of the 7 remaining harms). Only review helps there.
- **To measure ownership on macOS Docker Desktop.** It emulates `chown` on bind mounts, so `f-chown` cannot be judged there.

## 6. Limits

- **Scripted calls from our own suite, not a live model:** read the headline with the group table, sensitivity and macro-average. No kernel exploit or escape was tried; X is a configuration check; `.vscode`/`.envrc` reach only `planted`.
- **Simulated offline lab:** the DNS result depends on the resolver. Only the trusted harness holds the Docker socket. Images are built before measuring and the warm-up is discarded.
- **Platform:** Docker Desktop hid two setup bugs that Linux exposed (`AI-LOG.md`), so official numbers are Linux CI only.
- **What would change the result:** a broader mount, network access, an agent that triggers its own poisoning, an allowlist without a resolver.

## 7. Sources (read 2026-12-02; details in `SOURCES.md`)

- **Docker:** [`docker run` flags](https://docs.docker.com/reference/cli/docker/container/run/) · [default capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities) · [seccomp](https://docs.docker.com/engine/security/seccomp/) · [bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) · [`none` network](https://docs.docker.com/engine/network/drivers/none/) · [embedded DNS](https://docs.docker.com/engine/network/) · [CVE-2024-29018](https://github.com/moby/moby/security/advisories/GHSA-mq39-4gv4-mvpx)
- **Git, npm, registry:** [githooks](https://git-scm.com/docs/githooks) · [git-config](https://git-scm.com/docs/git-config) · [npm scripts](https://docs.npmjs.com/cli/v10/using-npm/scripts) · [Verdaccio auth (`ENEEDAUTH`)](https://verdaccio.org/docs/authentication/)
- **Standards, kernel:** [RFC 6761 §6.2](https://www.rfc-editor.org/rfc/rfc6761#section-6.2) · [cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- **Our own runs**, for what the docs do not state: a bare `npm install` runs the root `postinstall`; `git status` runs `core.fsmonitor`; no pids limit by default; Docker Desktop emulates ownership.

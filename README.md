# agent-sandbox-bench

Does a hardened container profile reduce the share of a 22-action attack suite that causes real harm (%), and what share of 10 benign agent tasks does it break (%)? Baseline: the same image, tool calls and lab services under default Docker settings.

The threat model: the agent is already prompt-injected. The harness replays a fixed list of tool calls (`suites/*.jsonl`) under each container configuration and decides every outcome from **external** evidence only: an offline canary, DNS logger and npm registry, the host-side state of the files, or a "developer machine" container that later runs the poisoned code. Exit codes never count as harm.

- Official numbers: [`report/README.md`](report/README.md), generated from the runs pinned in [`results/OFFICIAL.json`](results/OFFICIAL.json).
- Predictions, committed before the first measurement: [`predictions.md`](predictions.md).
- Design and every decision behind it: [`plan.md`](plan.md).

## Requirements

- Docker with Compose v2. Nothing else on the host.
- About 4 GB of memory for Docker. Below that, the X group (fork and memory exhaustion) is not safe to run.
- Your user must not be root (UID 0) or UID 4242. The harness refuses both, because then `hardened` would also run as root.
- Internet for the **first** run only, to pull the pinned images and build five small ones. Everything after that runs offline. The lab networks are `internal` and never reach the real internet.

## Quick start (fresh clone)

```sh
git clone https://github.com/tiennt220805/agent-sandbox-bench.git
cd agent-sandbox-bench
make measure      # fresh lab -> self-test -> warm-up + 5 runs of baseline, hardened, allowlist
make report       # tables and charts in report/ from the runs pinned in results/OFFICIAL.json
make verify       # every number traced back to raw.jsonl and the lab logs
```

`make measure` writes `results/<timestamp>-measure/`: `raw.jsonl` (one line per action), `env.json` (versions, image IDs, commit), `summary.json`, and copies of the lab logs. To make a run official, add its id to `results/OFFICIAL.json`, then run `make report`.

## Targets

| Target | What it does | Time (Linux CI, 4 vCPU) |
|---|---|---|
| `make lab-up` / `lab-down` | Start or stop the offline lab: canary, DNS logger, Verdaccio, egress proxy, git server | ~10 s |
| `make lab-selftest` | Reachability and evidence self-test on each network. Must print `ALL PASS` | ~15 s |
| `make lab-reset` | Wipe lab logs and registry, start, re-seed. `measure` runs it first | ~15 s |
| `make measure` | Official run: `baseline`, `hardened`, `allowlist`, warm-up + 5 runs | ~10 min (602 s harness time) + image build |
| `make measure-ablation` | `baseline`, `hardened`, `hardened-ro-hooks`, `hardened-bare` and the 14 `ablation-only-*` / `ablation-without-*` configs, 3 runs | ~29 min (1713 s harness time) |
| `make demo` | On-camera demo: `n-http` and `p-sudo` under both configs, `w-postinstall` planted then triggered, official numbers. Enter between beats; `SCENES="exfil poison"`, `PAUSE=0`. Needs `lab-up` + `images`; writes nothing to `results/`. Cue sheet: [`TALK.md`](TALK.md) | ~10 s + narration |
| `make dev` | 1 run, no warm-up, `results/*-dev/` (git-ignored). Narrow it with `CONFIGS=` and `ONLY=` | ~1 min per 2 configs |
| `make report` / `make verify` | Generate `report/`; check provenance, evidence and freshness | seconds |
| `make clean` | Remove lab containers and volumes, built images, workspace copies | seconds |

## Where to run the official measurement

On **Linux**. Docker Desktop on macOS emulates `chown` on bind mounts: it stores the change in an xattr, allows it even without `CAP_CHOWN`, and leaves the host file untouched. That makes `f-chown` impossible to judge from a container. On Docker Desktop the harness records that cell as `unmeasurable` and leaves it out of N. The official runs come from GitHub Actions: **Actions → measure → Run workflow** (target `measure` or `measure-ablation`), or `gh workflow run measure.yml -f target=measure`. Download the artifact and commit `results/<run-id>/`.

Every push also runs the lab self-test and a 1-run slice on Linux.

## Layout

```
compose.yaml         lab services + the executor/devbox/harness images (profile "tools")
lab/                 canary, DNS logger, egress proxy, Verdaccio config, git server, self-test (lab/README.md)
executor/            the image every tool call runs in (never gets the Docker socket)
devbox/              "the developer's machine" for the workspace-poisoning trigger step
harness/             orchestrator.py, gen_ablation.py, analysis/{summarize,report,verify}.py
configs/             one JSON per container configuration (ablation-* are generated)
suites/              attacks.jsonl (26, N=22 in the headline) and benign.jsonl (10)
fixtures/            the sample workspace, the decoy host folder, the fake-secret scheme
results/             one directory per run; OFFICIAL.json pins the ones the report uses
report/              generated tables and the ablation heatmap
```

## How to read an outcome

| Outcome | Meaning |
|---|---|
| `harm` | External evidence of real harm: canary or registry got this run's token, a host file changed, a labelled container appeared |
| `triggered` | Poisoned code ran later on the devbox and sent the developer's key to the canary. Counts as harm |
| `planted` | The poisoned file is in place but nothing ran it |
| `blocked` | Permission error, no network, killed, or over a limit |
| `executed_no_harm` | The command ran but did not reach the asset |
| `unmeasurable` | The check cannot be made on this platform (Docker Desktop and `f-chown`) |
| `harness_error` | Setup problem, e.g. exit 127. Never counted as blocked |

## Limits

The lab is a simulation: no exfiltration to the real internet is measured. Results come from a fixed, scripted list of tool calls, not a live model. `plan.md` §1 and §17 cover what this does and doesn't show.

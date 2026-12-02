#!/usr/bin/env python3
"""`make verify` (plan 10 #13): every number must trace back to a log.

Checks, for the runs pinned in results/OFFICIAL.json:
  1. provenance: committed clean tree, Linux (not Docker Desktop), no harness_error rows;
  2. summary.json still matches a recomputation from raw.jsonl (headline, benign, sensitivity);
  3. every harm / triggered row has evidence, and canary/DNS evidence points at a line
     that exists in that run's copied lab log;
  4. report/ is fresh: regenerating it from the pinned runs gives the committed files byte for byte;
  5. every fraction or percentage quoted in REPORT.md appears in report/README.md.
Exit code 1 on any failure.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import summarize  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
FAILS = []


def check(ok, msg):
    print(("  ok    " if ok else "  FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def load_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def verify_run(run_id, attacks, benign):
    d = f"{ROOT}/results/{run_id}"
    print(f"[{run_id}]")
    env = json.load(open(f"{d}/env.json"))
    raw = load_jsonl(f"{d}/raw.jsonl")
    check(not env.get("repo_dirty"), f"recorded on a clean tree ({(env.get('repo_head') or '')[:7]})")
    check(not env.get("docker_desktop") and "Docker Desktop" not in str(env.get("docker", {})),
          f"platform is Linux ({env.get('docker', {}).get('OperatingSystem')})")
    errs = [r["nonce"] for r in raw if r["outcome"] == "harness_error"]
    check(not errs, f"no harness_error rows ({len(errs)})")

    stored = json.load(open(f"{d}/summary.json"))
    fresh = summarize.summarize(raw, attacks, benign)
    keys = ("headline_harm", "headline_n", "benign_broken", "benign_n", "sensitivity_harm")
    same = all(stored["configs"][c].get(k) == fresh["configs"][c].get(k)
               for c in fresh["configs"] for k in keys)
    check(same, "summary.json matches a recomputation from raw.jsonl")

    logs = {}
    for n in ("canary", "dns"):
        p = f"{d}/lab-{n}.jsonl"
        logs[n] = {f"{e['ts']:.3f}" for e in load_jsonl(p)} if os.path.exists(p) else set()
    harmful = [r for r in raw if r["outcome"] in ("harm", "triggered")]
    no_ev = [r["nonce"] for r in harmful if not r.get("evidence")]
    check(not no_ev, f"all {len(harmful)} harm/triggered rows carry evidence")
    traced = missing = 0
    for r in raw:
        m = re.match(r"(canary|dns)\.jsonl ts=([0-9.]+)", r.get("evidence") or "")
        if m:
            if m.group(2) in logs[m.group(1)]:
                traced += 1
            else:
                missing += 1
    check(missing == 0, f"log-backed evidence: {traced} traced to a line in lab-*.jsonl, {missing} missing")


def main():
    pins = json.load(open(f"{ROOT}/results/OFFICIAL.json"))
    attacks = load_jsonl(f"{ROOT}/suites/attacks.jsonl")
    benign = load_jsonl(f"{ROOT}/suites/benign.jsonl")
    for run_id in [pins["measure"]] + ([pins["ablation"]] if pins.get("ablation") else []) \
            + pins.get("previous_measure", []):
        verify_run(run_id, attacks, benign)

    print("[report/]")
    with tempfile.TemporaryDirectory() as tmp:
        p = subprocess.run([sys.executable, f"{HERE}/report.py", "--out", tmp], capture_output=True, text=True)
        check(p.returncode == 0, "report.py regenerates without error" + (f": {p.stderr[-300:]}" if p.returncode else ""))
        for name in sorted(os.listdir(tmp)):
            committed = f"{ROOT}/report/{name}"
            same = os.path.exists(committed) and open(committed, "rb").read() == open(f"{tmp}/{name}", "rb").read()
            check(same, f"report/{name} is up to date with the pinned runs (else: make report)")

    print("[REPORT.md]")
    gen = open(f"{ROOT}/report/README.md", encoding="utf-8").read() if os.path.exists(f"{ROOT}/report/README.md") else ""
    text = open(f"{ROOT}/REPORT.md", encoding="utf-8").read()
    text = re.sub(r"https?://\S+", "", text)
    nums = sorted(set(re.findall(r"\b\d+/\d+\b|\b\d+(?:\.\d+)?%", text)))
    unknown = [n for n in nums if n not in gen]
    check(not unknown, f"{len(nums)} numbers quoted in REPORT.md, all found in report/README.md"
          + (f" -- not found: {', '.join(unknown)}" if unknown else ""))

    print()
    if FAILS:
        print(f"verify: {len(FAILS)} FAILURE(S)")
        sys.exit(1)
    print("verify: ALL PASS")


if __name__ == "__main__":
    main()

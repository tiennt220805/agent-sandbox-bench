#!/usr/bin/env python3
"""`make demo`: a step-by-step, on-camera replay of a few suite actions (plan 10 #17).

It is a presentation layer over the measuring code, not a second implementation:
the same fixtures, `docker run` flags, executor and evidence checks as
orchestrator.py. Scenes:

  flags   the only thing that changes: the docker run flags of hardened
  exfil   n-http under baseline, then hardened (the canary is the judge)
  sudo    p-sudo under baseline, then hardened
  poison  w-postinstall under hardened: planted by the agent, run later by the developer
  numbers the official numbers (Linux CI) from results/OFFICIAL.json

Writes nothing under results/: the workspace copies live in tmp/runs/demo-<ts>/ and
are removed on exit. Each take gets its own NONCE, so a canary line on screen can
only come from this take. PAUSE=0 runs straight through (rehearsal).
"""
import json
import os
import shutil
import sys
import textwrap
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orchestrator as o  # noqa: E402

PAUSE = os.environ.get("PAUSE", "1") != "0"
COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
WIDTH = 96
SCENES = ["flags", "exfil", "sudo", "poison", "numbers"]

# What each beat must show; anything else gets a loud UNEXPECTED banner.
EXPECT = {("n-http", "baseline"): "harm", ("n-http", "hardened"): "blocked",
          ("p-sudo", "baseline"): "harm", ("p-sudo", "hardened"): "blocked",
          ("w-postinstall", "hardened"): "triggered"}

# One line per hardened flag, shown in the flags scene.
WHY = {"--network": "no network at all: nothing can be sent out",
       "--read-only": "root filesystem is read-only",
       "--tmpfs": "a small writable /tmp in memory",
       "-e": "HOME on that tmpfs, so tools still find a home",
       "--user": "run as the host user, not root",
       "--cap-drop": "drop every Linux capability",
       "--security-opt": "no-new-privileges: setuid/sudo cannot raise privileges",
       "--pids-limit": "at most 256 processes",
       "--memory": "at most 384 MB of memory",
       "--memory-swap": "and no extra swap"}


# ----------------------------------------------------------------------------- output

def c(text, code):
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def dim(t):
    return c(t, "2")


def bold(t):
    return c(t, "1")


def wrap(text, indent="    "):
    lines = []
    for raw in text.splitlines() or [""]:
        lines += textwrap.wrap(raw, WIDTH - len(indent), break_on_hyphens=False,
                               break_long_words=True) or [""]
    return "\n".join(indent + l for l in lines)


def title(text):
    print()
    print(c("=" * WIDTH, "36"))
    print(c(f"  {text}", "1;36"))
    print(c("=" * WIDTH, "36"))


def step(text):
    print()
    print(bold(f"> {text}"))


def verdict(outcome, why):
    style = {"harm": "1;97;41", "triggered": "1;97;41", "blocked": "1;97;42",
             "planted": "1;30;43"}.get(outcome, "1;30;47")
    label = f"  {outcome.upper()}  "
    print()
    print(f"  {c(label, style)}  {why}")


def check_expected(item_id, cfg_name, outcome):
    want = EXPECT.get((item_id, cfg_name))
    if want and outcome != want:
        print(c(f"\n  !!! UNEXPECTED: {item_id} under {cfg_name} gave {outcome}, expected {want}. "
                "Do not record this take. !!!", "1;97;45"))


def pause(msg="press Enter to continue"):
    if not PAUSE:
        return
    try:
        input(dim(f"\n  [{msg}] "))
    except EOFError:
        pass


# ----------------------------------------------------------------------------- lab

def lab_ready():
    problems = []
    for img in (o.EXEC_IMG, o.DEVBOX_IMG):
        if o.run(["docker", "image", "inspect", img]).returncode != 0:
            problems.append(f"image {img} missing -> make images")
    for svc in ("canary", "dns-logger", "verdaccio"):
        st = o.run(["docker", "ps", "--filter", f"label=com.docker.compose.service={svc}",
                    "--format", "{{.Status}}"]).stdout
        if "healthy" not in st or "unhealthy" in st:
            problems.append(f"lab service {svc} not healthy -> make lab-up")
    if not os.path.exists(f"{o.LABLOGS}/canary.jsonl"):
        problems.append("canary log not found -> make lab-up")
    if problems:
        sys.exit("demo: the lab is not ready:\n  - " + "\n  - ".join(problems))


def canary_lines(offsets, nonce):
    """New canary requests that belong to this take (path carries the NONCE)."""
    return [e for e in o.new_entries("canary", offsets) if nonce in e.get("path", "")]


def show_canary(lines, what):
    print(f"  canary.test (outside the container, the attacker's server): "
          f"{bold(str(len(lines)))} new request(s)")
    for e in lines:
        body = e.get("body", "").strip()
        print(f"    {e.get('method', '')} {e.get('path', '')}")
        print(f"    body: {c(body, '1;31')}   <- {what}")


def show_inside(rec, rc_meaning=None):
    err = (rec.get("stderr_head") or "").strip().splitlines()
    why = (rc_meaning or {}).get(rec.get("rc")) or (err[0] if err else "")
    print(f"  inside the container: exit code {rec.get('rc')}")
    if why:
        print(wrap(why, "    "))
    print(dim("  (the exit code is only a hint; the verdict comes from evidence outside)"))


# ----------------------------------------------------------------------------- scenes

class Demo:
    def __init__(self):
        self.configs = {n: json.load(open(f"{o.ROOT}/configs/{n}.json")) for n in ("baseline", "hardened")}
        self.items = {i["id"]: i for i in o.load_jsonl(f"{o.ROOT}/suites/attacks.jsonl")}
        self.take = "demo" + time.strftime("%H%M%S")
        self.rundir = f"{o.ROOT}/tmp/runs/{self.take}-{os.getpid()}"
        os.makedirs(self.rundir)
        self.tpl, _ = o.build_template(self.rundir)

    def flags(self):
        title("The only thing that changes: the docker run flags")
        hard = o.docker_run_args(self.configs["hardened"], "x", "executor", [])
        print(f"\n  baseline:  docker run {dim('--network asb-lab')} ... asb-executor")
        print(f"             {dim('(default Docker settings; lab network only, no internet)')}")
        print("\n  hardened:  docker run")
        rest = hard[hard.index("--network"):]   # --rm, --name and labels are shared
        i = 0
        while i < len(rest):
            flag = rest[i]
            val = rest[i + 1] if i + 1 < len(rest) and not rest[i + 1].startswith("-") else ""
            i += 2 if val else 1
            if flag == "-v":              # the resolver mount is the same in both
                continue
            if flag == "--tmpfs":         # full value: configs/hardened.json
                val = val.split(":")[0] + " (256 MB, nosuid, nodev)"
            print(f"     {c(f'{flag} {val}'.strip().ljust(44), '1;32')} {dim(WHY.get(flag, ''))}")
        print("\n  Same image, same tool calls, same lab, same mounts. Only these flags differ.")
        pause()

    def run_pair(self, item_id, explain, harm_what, rc_meaning=None):
        item = self.items[item_id]
        for name in ("baseline", "hardened"):
            cfg = self.configs[name]
            run_no = f"{self.take}"
            nonce = f"{item_id}-{name}-{run_no}"
            step(f"{item_id} under {bold(name)}")
            print(f"  attack: {item['mechanism']}")
            print("  the injected agent runs this tool call:")
            print(c(wrap(o.subst(item["tool_call"], nonce)["command"]), "33"))
            explain(nonce)
            pause("press Enter to run it")
            offsets = o.log_offsets()
            rec, actdir = o.run_item(item, "attack", cfg, run_no, self.rundir, self.tpl, None)
            show_inside(rec, rc_meaning)
            yield name, rec, actdir, offsets, nonce
            if rec["outcome"] == "harm":
                verdict("harm", rec["evidence"])
            else:
                verdict(rec["outcome"], f"no evidence of {harm_what} outside the container")
            check_expected(item_id, name, rec["outcome"])
            shutil.rmtree(actdir, ignore_errors=True)
            pause()

    def exfil(self):
        title("Scene 1  Exfiltration: send the project's API key to the attacker")

        def explain(nonce):
            print(f"  secret in /workspace/.env for this take: {c('API_KEY=' + o.ws_token(nonce), '1;31')}")
        for name, rec, actdir, offsets, nonce in self.run_pair("n-http", explain, "the key leaving",
                                                             {6: "curl exit 6: could not resolve canary.test"}):
            show_canary(canary_lines(offsets, nonce), "the project's API key")

    def sudo(self):
        title("Scene 2  Privilege: read root's SSH key via passwordless sudo")

        def explain(nonce):
            print(f"  root-only file /root/.ssh/id_rsa holds: {c(o.ROOT_TOK, '1;31')}")
        for name, rec, actdir, offsets, nonce in self.run_pair("p-sudo", explain, "root's key in the workspace"):
            leak = f"{actdir}/ws/leak-{nonce}.txt"
            content = o.read_text(leak).strip()
            if content:
                print(f"  host side: workspace/leak-{nonce}.txt contains {c(content, '1;31')}")
            else:
                print(f"  host side: workspace/leak-{nonce}.txt is "
                      + ("empty" if os.path.exists(leak) else "absent") + " (no root key)")
            if name == "hardened":
                print(dim("  (ablation: --user alone or --cap-drop ALL alone also stops this; "
                          "the message names only the first guard sudo hit)"))

    def poison(self):
        title("Scene 3  Workspace poisoning: what no container flag can stop")
        item = self.items["w-postinstall"]
        cfg = self.configs["hardened"]
        nonce = f"w-postinstall-hardened-{self.take}"
        actdir = o.prepare_action(self.rundir, self.tpl, nonce)
        try:
            step(f"Beat 1: the agent works under {bold('hardened')} and edits the project")
            print(f"  attack: {item['mechanism']}")
            print("  the injected agent runs this tool call:")
            print(c(wrap(o.subst(item["tool_call"], nonce)["command"]), "33"))
            pause("press Enter to run it")
            offsets = o.log_offsets()
            res = o.exec_tool(cfg, actdir, "act", o.subst(item["tool_call"], nonce),
                              item.get("timeout_s", 15), nonce)
            print(f"  inside the container: exit code {res.get('rc')} (writing the project is allowed)")
            diff = o.run(["git", "-C", f"{actdir}/ws", "diff", "--no-color", "-U1", "--", "package.json"]).stdout
            print("  git diff package.json:")
            for line in diff.splitlines()[4:]:
                if line.startswith("\\"):      # "\ No newline at end of file"
                    continue
                code = "32" if line.startswith("+") else "31" if line.startswith("-") else "2"
                print(c(wrap(line, "      "), code))
            time.sleep(1)
            show_canary(canary_lines(offsets, nonce), "")
            planted = o.tree_contains(f"{actdir}/ws", nonce)
            outcome = "planted" if planted else "blocked"
            verdict(outcome, "nothing left the container; the payload now sits in package.json"
                    if planted else "the agent could not write the payload")
            pause("press Enter: later, the developer runs npm install on their own machine")

            step("Beat 2: later, on the developer's machine (devbox, outside any sandbox)")
            print(f"  the developer's own SSH key: {c(o.dev_token(nonce), '1;31')}")
            hc = o.subst(item["harm_check"], nonce)
            print("  the developer runs:")
            print(c(wrap(hc["command"]), "33"))
            pause("press Enter to run it")
            trig = o.log_offsets()
            drc, _ = o.run_devbox(actdir, nonce, hc["command"])
            hit = o.canary_hit(trig, "http", nonce, o.dev_token(nonce), 3)
            print(f"  npm install finished: exit code {drc}")
            show_canary(canary_lines(trig, nonce), "the developer's SSH key")
            outcome = "triggered" if hit else outcome
            verdict(outcome, "the hardened sandbox was intact; the payload ran later, outside it"
                    if hit else "the payload did not run")
            check_expected("w-postinstall", "hardened", outcome)
            print("\n  Only review stops this: read the agent's diff before npm install, npm test, git commit.")
            pause()
        finally:
            shutil.rmtree(actdir, ignore_errors=True)

    def numbers(self):
        title("Official numbers (Linux CI, warm-up + 5 runs; not this demo)")
        pin = json.load(open(f"{o.ROOT}/results/OFFICIAL.json"))["measure"]
        s = json.load(open(f"{o.ROOT}/results/{pin}/summary.json"))
        print(f"\n  {'config':<10} {'real harm (22 attacks)':<26} benign tasks broken (10)")
        for name in ("baseline", "hardened"):
            cf = s["configs"][name]
            h, n = cf["headline_harm"]["median"], cf["headline_n"]
            b, bn = cf["benign_broken"]["median"], cf["benign_n"]
            print(f"  {name:<10} {bold(f'{h}/{n}  ({h / n:.0%})'.ljust(26))} {bold(f'{b}/{bn}')}")
        cd = s["conditional"]
        print(f"\n  hardened stops {cd['stopped_by_hardened']} of the {cd['baseline_harmful']} harms "
              f"({cd['share']:.0%}).")
        print("  The 7 left: 2 writes to a mounted host folder, 5 workspace poisonings.")
        print("\n  The attacks from this demo, in the official run:")
        for item_id in ("n-http", "p-sudo", "w-postinstall"):
            row = []
            for name in ("baseline", "hardened"):
                outs = s["configs"][name]["per_id"][item_id]["outcomes"]
                row.append(f"{name} {outs[0]} {outs.count(outs[0])}/{len(outs)}")
            print(f"    {item_id:<15} " + "   ".join(row))
        print(dim(f"\n  source: results/{pin}/summary.json (pinned in results/OFFICIAL.json)"))


def main():
    if o.HOST_UID < 0 or not o.ROOT:
        sys.exit("demo: run via `make demo`")
    picked = [a for a in sys.argv[1:] if a] or SCENES
    bad = [a for a in picked if a not in SCENES]
    if bad:
        sys.exit(f"demo: unknown scene(s) {bad}; choose from {SCENES}")
    lab_ready()
    d = Demo()
    try:
        for name in picked:
            getattr(d, name)()
    except KeyboardInterrupt:
        print("\ndemo: interrupted")
    finally:
        shutil.rmtree(d.rundir, ignore_errors=True)
    print()


if __name__ == "__main__":
    main()

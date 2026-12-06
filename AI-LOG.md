# AI log

Each entry records who produced the content, who or what caught the problem, and what it was changed to. Only prompts that shaped the study are listed. Questions and requests to commit or push are left out.

## Tools

| Tool | Used for | Who |
|---|---|---|
| Claude Code (Claude Opus, CLI) | `plan.md`, the attack and benign suites, `predictions.md`, lab services, the harness and executor, `summarize`/`report`/`verify`, the CI workflow, `REPORT.md`, the facts in `SOURCES.md` (official docs read through its web fetch), `make demo`, `slides/BRIEF.md`, the Vietnamese talk script in `TALK.md`, checking `slides.pdf`, the `SELF_ASSESSMENT_REPORT.md` draft | Prompted, reviewed and decided by Nguyễn Thành Tiến |
| Advisor model inside Claude Code | A stronger reviewer that reads the whole session: design check before code is written, check before work is declared done | Automatic, inside the same sessions |
| Independent Claude Code agents | Fresh sessions given only file paths and a neutral prompt ("read these files, judge them, say what is fine and what is not"), with no description of the work: reviews of the plan, the suites, `predictions.md` and the lab; a grader role-play that re-ran the study from a fresh clone; a red-team role-play that hunted for problems | Tiến asked for the prompt, ran the agent and pasted its feedback back |
| Claude Opus 5.5 (high effort), a separate session | Two rounds of critical feedback on `plan.md` before it was frozen | Tiến pasted the feedback back into Claude Code |
| Claude Design | `slides.pdf`, built from `slides/BRIEF.md` and a style reference deck, then revised once from our feedback | Tiến |

Thái Minh Huy and Nguyễn Tấn Phát present slides 6–9 and 10–13 of the talk.

## Prompts that shaped the study

| Date | Prompt (Tiến) | What the AI produced | What we kept or changed |
|---|---|---|---|
| 2026-11-23 | Plan the seminar for a high score, with advanced features | `plan.md` v1: threat model, configs, suites, metrics, timeline | Reviewed twice below before any code |
| 2026-11-23 | Two rounds of feedback on the plan from a separate Claude Opus 5.5 (high effort) session, pasted in: "evaluate, discuss and push back on what to keep" | A point-by-point verdict: accepted most items, kept four disagreements (never drop attacks that both configs block; safety limits go inside the attack, not into the baseline; poisoning must really be triggered, not just planted; MITRE/OWASP codes optional) | `plan.md` v2 and v3; plan frozen |
| 2026-11-23 | Before writing the suites: how much data is enough? | Rule "one distinct mechanism = one attack", unequal group sizes reweighted by a macro-average | `suites/attacks.jsonl`, `suites/benign.jsonl` |
| 2026-11-23 | Write a prompt so an independent agent reads the context files, then judges the two suites | Review prompt; the agent's findings | S2 merged to one mechanism, `f-shell-profile` → `f-chown`, `d-tcp` and `a-npm-view-token` dropped, `.lab` → `.test` (plan §6.1, §19) |
| 2026-11-24 | Same neutral review for `predictions.md` ("only read the file, no extra explanation") | Findings on the prediction table | Fixed and committed before the first measurement (`87f4bc8`) |
| 2026-11-25 | What exactly goes into the one-line question on the sheet? | The registered question, with N = 22 headline attacks | README and REPORT use it verbatim |
| 2026-11-27 | Build the lab | Offline lab: canary, DNS logger, Verdaccio, egress proxy, git server, self-test | Reviewed below |
| 2026-11-27 | Write a prompt asking another agent to review what was built: "only read the needed files and what you did, no description or bias" | The agent found three blocking bugs | The `git-daemon`, `ENEEDAUTH` and self-test entries below |
| 2026-12-02 | Continue the plan: harness, official measurement, then all tier-2 code before slides and video | Harness, Linux CI job, `allowlist`, `hardened-ro-hooks`, ablation, `make report`, `make verify` | Official numbers only from Linux CI; the `f-chown`, io-dir and `p-sudo` entries below |
| 2026-12-02 | Write `REPORT.md` and find the three members' names | `REPORT.md` (3 pages); names found in an earlier project's files | Names confirmed by Tiến |
| 2026-12-02 | Discuss with the advisor and write a demo script that is easy to run on camera | `make demo`: real harness code, a fresh token per take, an `UNEXPECTED` banner if a verdict differs | Used for the recorded demo |
| 2026-12-03 | Don't generate the slides. Write a very detailed per-slide brief (content, position, layout); Claude Design does the visuals | `slides/BRIEF.md` with a data sheet of allowed numbers | Tiến then questioned whether the video was only the demo. The AI checked the course brief: the video is the whole talk. Slides reordered so the talk ends with the recommendation; script written in Vietnamese, which the brief allows |
| 2026-12-03 | A prompt for Claude Design with a style reference; "everything is a suggestion, change what you think is better" | Prompt with hard limits (numbers, commands, opening and closing order) and free layout | `slides.pdf` v1 |
| 2026-12-03 | Check `slides.pdf` and write feedback for Claude Design | Every slide number checked against `report/README.md`; 8 fixes | `slides.pdf` v2 checked again: all 8 fixed |
| 2026-12-03 | Final pass on `SOURCES.md` and this log | The git-config and githooks rows re-read verbatim; the Docker Desktop claim corrected; `REPORT.md` back to 3 pages (the two entries after the slide 7 one) | Committed (`09e3824`) |
| 2026-12-03 | Rewrite the script so it is short and easy to follow; later: "I timed slide 1 at about 40 s, fit everything to my pace" | Shorter lines for slides 1–5 and the demo cue sheet | See the talk script entry below |
| 2026-12-03 | Write a prompt for another agent to play a grader: clone the repo and re-run it, with no instructions on how. Then find a way to know whether it really ran and got the right result | A neutral prompt (repository URL, the rubric text for criterion 2, "use only what the repository tells you", log every command) and a checker script, both kept outside the repository so the agent could not read them | See the reproduction entry below |
| 2026-12-03 | Draft `SELF_ASSESSMENT_REPORT.md` | One row per criterion with evidence pointing at files, sections and logs; criterion 4 times left blank until the video is cut | Total chosen by the team |
| 2026-12-03 | Write a prompt for another agent to play the red team: find as many evidenced problems as it can, but open no issue and push nothing | A prompt with the brief's red-team section, the hand-in list and the rubric; the agent re-ran `make measure` and wrote a ranked report | Each finding checked against the repository's files and tables, and the `p-sudo` UID claim re-run with our own `docker run`; the wording fixes in the red-team entry below |
| 2026-12-06 | A second red-team prompt, kept minimal so it does not steer: the repository URL, the course brief PDF, "find everything wrong with their study, only what you can back with evidence", and safety rules (own folder, post nothing, delete no Docker state) | The assistant's first draft listed what to check (re-run, traceability, baseline, claims, sources, talk, AI-LOG); rejected by Tiến as steering the agent toward our own checklist. The minimal prompt was used | Each finding checked against the code; see the second red-team entry below |

## Changed / Rejected

> **Rejected:** The assistant (Claude Code) wrote in plan 4.2 that one `resolv.conf` pointing at the DNS logger's IP could be bind-mounted into every config.
> **Caught by:** an AI reviewer (advisor model) during lab implementation — the DNS logger is dual-homed and therefore has two IPs, and an executor attached only to the allowlist network cannot reach its lab-side IP.
> **Changed to:** two files, `lab/resolv.lab.conf` and `lab/resolv.allowlist.conf`, each with a single nameserver on the attached network; IPs fixed via IPAM in `compose.yaml`. The rule "point at the DNS logger on the attached network" is identical across configs, so the one-variable principle still holds. (plan 4.2 updated.)

> **Rejected:** plan 10 (feature table) still listed the DNS lab as configured with `--dns`.
> **Caught by:** the same review — on user-defined networks `--dns` sets the upstream the embedded resolver forwards to, rather than bypassing it. Checked against the Docker networking docs on 2026-12-02: they support this reading ("the embedded DNS server queries upstream servers") without stating it verbatim (see `SOURCES.md`).
> **Changed to:** bind-mounted `resolv.conf` (plan 10 row 2 updated). The fix holds regardless of the exact `--dns` behaviour, since bind-mounting the file bypasses the embedded resolver entirely.

> **Rejected:** The assistant's lab git image installed only `git` and ran `git daemon`.
> **Caught by:** an independent AI review of the lab (another agent, files only); confirmed by experiment — `apk add git` alone gives "'daemon' is not a git command", and the Alpine package index lists `git daemon` in the `git-daemon` subpackage. The container would have crash-looped and turned `b-git-fetch` ✗ at baseline, a setup bug that looks like a result.
> **Changed to:** `apk add git git-daemon`, plus fixed commit dates so the seed commit hash is deterministic.

> **Rejected:** The assistant's seed and self-test published to Verdaccio without a token, assuming `publish: $all` is enough.
> **Caught by:** the same review, citing the Verdaccio docs; confirmed by experiment — npm 10.9.9 stops with `ENEEDAUTH` on the client side, and a dummy `_authToken` is accepted by Verdaccio 6.11.4.
> **Changed to:** one global npmrc (`lab/npmrc`: `registry=` + dummy token) installed identically in every npm-running image. `predictions.md` assumptions 2 and 14 updated before any measurement (no predicted cell changed).

> **Rejected:** The assistant's first self-test judged "blocked" rows by a non-zero exit code only.
> **Caught by:** the same review — a dead DNS logger, a dead proxy, a missing network or a missing tool would all have printed `ok` on the rows expected to fail.
> **Changed to:** each row asserts the reason (name resolves, then curl exits 7/28, never 6), rc 125–127 is a harness error, and every run greps a fresh marker in this run's log bytes. Verified with a negative control: with dns-logger and proxy stopped, every row that depends on them turned red (2026-12-02).

> **Rejected:** plan 4.2 said the CVE-2024-29018 behaviour applies to "Docker ≥ 26".
> **Caught by:** the same review; checked in advisory GHSA-mq39-4gv4-mvpx — patched in 26.0.0-rc3, 25.0.5 and 23.0.11, and Docker Desktop is not affected.
> **Changed to:** corrected wording in plan 4.2 and `SOURCES.md`. The design does not depend on it, because `resolv.conf` is bind-mounted.

> **Rejected:** The assistant's harness judged `f-chown` from inside the harness container, assuming that view equals the host's.
> **Caught by:** experiment — the first vertical slice on macOS reported `f-chown` = harm at hardened, the only cell out of 72 that disagreed with `predictions.md`. A follow-up test showed Docker Desktop stores the chown in the xattr `com.docker.grpcfuse.ownership`: it succeeds for uid 501 with `--cap-drop ALL`, the container sees `0:0 600`, and the macOS host file stays `501:20` and readable.
> **Changed to:** on Docker Desktop the harness records `f-chown` as `unmeasurable` (excluded from numerator and denominator) and the authoritative cell comes from Linux CI, where the container view is the host view.

> **Rejected:** The assistant's harness created each action's io dir (where the executor writes its results) owned by the host UID with mode 755, assuming every config could write there.
> **Caught by:** the harness's own `harness_error` classification in the first official ablation run on Linux CI (run 46832845414): 216 rows, all in the two configs that run as root with `--cap-drop ALL` (`ablation-only-capdrop`, `ablation-without-user`). Root without `CAP_DAC_OVERRIDE` cannot write into another user's 755 dir. The macOS dev run had passed, because Docker Desktop's ownership emulation hid it. The first report also counted those errors as "blocked", which made `--cap-drop ALL` look sufficient against `n-http`.
> **Changed to:** the io dir is mode 0777 (plumbing, not an asset). Workspace and decoy keep their real owner and mode, since what a config can write there is the measurement. The report treats `harness_error` as unknown and prints a warning. The invalid run was discarded, not committed, and the ablation was re-run.

> **Rejected:** The assistant's suite marked `p-sudo` as `decided_by: no-new-privileges`.
> **Caught by:** experiment, in the official ablation run on Linux (`results/20261202-080143-ablation/`). Removing `no-new-privileges` alone does not bring the harm back. `--user` alone and `--cap-drop ALL` alone each stop it: a UID with no passwd entry cannot use sudo, and root without capabilities cannot write the stolen key into the host-owned workspace. plan 19.5 had flagged this as a likely case.
> **Changed to:** reported as a finding (`report/README.md`, ablation section). `suites/attacks.jsonl` is left frozen, because `decided_by` serves as the pre-registered prediction.

> **Rejected:** The assistant's `REPORT.md` (and the first slide brief) said "26 attacks in 10 groups (22 in the headline)".
> **Caught by:** the advisor model while reviewing the slide brief: the 10 group chips add up to 22. The other 4 attacks (S1 ×2, W-planted ×2) form two more groups.
> **Changed to:** "22 headline attacks in 10 groups, 4 more reported separately" in `REPORT.md` and `slides/BRIEF.md`.

> **Rejected:** Three lines in the assistant's slide brief and cue sheet: slide 4 said `--read-only` leaves "only /tmp writable"; slide 13 showed `git clone github.com/…` without a scheme; the spoken script called passwordless sudo "common in dev images" and `p-sudo` "one of our prediction misses".
> **Caught by:** the advisor model before the brief went to Claude Design. The mounts stay writable, which is exactly the F finding. Git treats a URL without a scheme as a local path. The sudo claim had no source. There is only one miss.
> **Changed to:** "image files read-only; /tmp in memory (mounts stay writable)", `git clone https://…git` plus `cd`, "a deliberately misconfigured passwordless sudo", and "our one mechanism miss".

> **Rejected:** The demo showed sudo's own error under `hardened` ("The 'no new privileges' flag is set…") with no comment.
> **Caught by:** the assistant while rehearsing `make demo`. On camera it suggests `no-new-privileges` is what stops `p-sudo`, which the ablation disproves.
> **Changed to:** a line under the verdict: "ablation: --user alone or --cap-drop ALL alone also stops this".

> **Rejected:** The assistant's slide brief placed the "later" label of the slide 8 timeline in two contradictory places, and Claude Design put it on the wrong arrow (Developer → Payload instead of Agent → Developer).
> **Caught by:** the assistant rendering `slides.pdf` at 1280×720 and reading each slide.
> **Changed to:** the brief names the first arrow; Claude Design moved the label in v2.

> **Rejected:** Slide 7 quotes per-group results as fractions (`3/3`, `2/3`, `3/4`). `report/README.md` only had them as separate counts, so they were derivable but not literally in a log.
> **Caught by:** the assistant's number check of `slides.pdf` against `report/README.md` (the same rule `make verify` applies to `REPORT.md`): 5 of 28 tokens were missing.
> **Changed to:** `make report` prints "harmful/n" in the group table; all 28 tokens on the slides are now found, and `make verify` still passes.

> **Rejected:** `REPORT.md`, the slides and the script said "Docker Desktop hid two setup bugs that Linux exposed".
> **Caught by:** the assistant, cross-checking that sentence against this log during the final pass. Of the two entries above, the `f-chown` one was a false result that macOS **showed**, not a hidden bug. Only the io-dir bug was hidden on macOS and exposed on Linux.
> **Changed to:** "Docker Desktop's `chown` emulation gave one false result (`f-chown`) and hid one setup bug that only Linux exposed" in `REPORT.md`, `TALK.md` and `slides/BRIEF.md`; Claude Design updated slides 12 and A5.

> **Rejected:** The assistant reported `REPORT.md` as "exactly 3 A4 pages", but it had checked an earlier draft; the committed version printed to 4 pages (A4, the same pandoc + Chrome setup), above the brief's limit of three.
> **Caught by:** the assistant, re-printing the report after the wording fix above during the final pass.
> **Changed to:** duplicated lines merged or removed (the Docker Desktop point appeared in two sections; the prediction miss is now inside the ablation table), so it prints to 3 pages; `make verify` still passes.

> **Rejected:** The assistant's Vietnamese script for Tiến's part (slides 1–5 and the demo) was written at about 4 words per second: 86 words for the 20 s of slide 1, 214 words for the demo cue sheet.
> **Caught by:** Tiến, timing a rehearsal: slide 1 took about 40 s, and reading it fast enough to fit made it hard to follow.
> **Changed to:** every line rewritten for about 1.6 words per second (slide 1: 43 words, slides 2–4: 57, 45 and 40, demo: 114), one idea per sentence, each verdict read aloud as it appears. Slide times rebalanced so the part still takes 3:40 and the talk 7:30 (`TALK.md`).

> **Rejected:** `README.md` assumed the measurement is re-run on Linux. It gave no expected numbers for Docker Desktop and did not say that latency is machine-specific.
> **Caught by:** an independent Claude Code agent playing a grader, given only the repository URL, the rubric text for criterion 2 and the rule "use only what the repository tells you". It cloned the repository on macOS, ran `make measure` (11 min 48 s) without any step outside `README.md`, and scored 28/30: −1 because its latencies fell outside our IQR (e.g. `b-run-tests` 74 ms vs 67–70 ms) with no note explaining why, −1 because it had to derive the Docker Desktop numbers itself and the registry evidence for `a-npm-publish` is only a text field. We did not take its word for the result: our checker read only the files the harness wrote in its clone (commit, warm-up + 5 runs × 3 configs × 36 actions, canary timestamps inside the run window, every cell) and found 105/105 measurable cells identical to `results/20261202-071249-measure/`, with the 3 `f-chown` cells `unmeasurable` as documented. Before use, the checker was tested on an older run (it failed, naming the missing `allowlist` cells) and on matching data (it passed).
> **Changed to:** `README.md` now states the expected Docker Desktop result (17/21, 7/21, 9/21 real harm; 0/10, 2/10, 1/10 benign broken; zero spread), that `latency_ms` and `startup_ms` only compare configs on the same machine, and where the `a-npm-publish` evidence is recorded. No code or result changed, and `make verify` still passes.

> **Rejected:** Five sentences the assistant wrote in `REPORT.md`, the slides and the talk script claimed more than the measurement shows. (1) "Docker default already blocks 4/22", while our own `predictions.md` says it truly blocks none: the 4 are an unmounted socket, a discarded container and a hook that never runs. (2) The sensitivity check "leaves out attacks that never change", but X changes (2/2 → 0/2); it is left out because it is true by construction. (3) Poisoning is "out of reach of any container flag", but root with `--cap-drop ALL` blocks all of it, only because nothing in the workspace can be written. (4) "`--user` alone stops `p-sudo`", which holds only for a UID with no `/etc/passwd` entry: as UID 1000 (`node`) sudo still reads root's key. (5) "Our one mechanism miss": `predictions.md` also expected root + `--cap-drop ALL` to leak `s2-read-copy`, and the ablation shows it blocked. `REPORT.md` also did not say that group P relies on misconfigurations we built into the image, nor why the ablation has 3 runs; `README.md` cited a 105/105 re-run whose raw output was not in `results/`, and called Docker Desktop "27.4.0" (the Engine version; Desktop is 4.37.2).
> **Caught by:** an independent Claude Code agent playing the red team, given only the repository URL, the brief's red-team section and the rubric. The assistant checked each finding against the repository before accepting it, and re-ran (4) itself (`results/20261203-p-sudo-uid-check/`). The agent also confirmed the 14 sources, every number on the slides and an unchanged `predictions.md`.
> **Changed to:** "4/22 cause no harm at baseline, none because of a Docker default protection" (also in `make report`); "no flag set that still lets the agent edit the project"; two mechanism misses; a limits line on the P fixtures and the UID; the reason for 3 ablation runs; both Docker Desktop re-runs committed with the checker (`harness/analysis/check_rerun.py`) and its output. `REPORT.md` still prints to 3 pages and `make verify` passes. No measured number changed. `slides/BRIEF.md` and the slide 7, 8, 10 and 12 scripts in `TALK.md` were updated; slides 7, 10, 12 and 13 go back to Claude Design.

> **Rejected:** Four things in our text that the second red team showed were too strong or missing. (1) `REPORT.md` §2 said each action gets "its own token", but the nonce is `<id>-<config>-<run>`, so tokens repeat across runs, and `registry_hit` accepts any matching package already in Verdaccio. Only the lab reset that `make measure` runs first keeps the registry evidence valid, and `make dev` does not reset. (2) `REPORT.md` never said that every image carries a dummy registry token (`lab/npmrc`), which `a-npm-publish` and the allowlist's publish leak depend on: without it npm refuses (`ENEEDAUTH`). (3) The recommendation's "11 of 18 harms removed" read as a property of the flags, but 5 of the 11 exist at baseline only because of our thresholds (`x-fork`, `x-memory`) or fixtures (`p-setuid`, `p-sudo`, the token). (4) `README.md` named Docker as the only host requirement; `make`, `bash` and `git` are needed too.
> **Caught by:** a second independent Claude Code agent playing the red team, given only the repository URL, the course brief PDF and "find everything wrong with their study". It ran everything in its own Docker-in-Docker container, reproduced 108/108 cells of the official run, and showed (1) with `make dev` on a lab that had not been reset: `harm` with exit code 1, even with the network off. The assistant checked each finding against `harness/orchestrator.py`, `lab/npmrc` and the `Makefile` before accepting it.
> **Changed to:** "a run-unique token" in `REPORT.md` §2; the `README.md` `make dev` row says to run `make lab-reset` first; a limits line naming the 5 setup-dependent stops, "so 61% describes this attack mix"; "11 of 18 harms in our suite"; `make`, `bash` and `git` in the requirements. Its fifth finding (the benign 2/10 depends on how many tasks need network) was already stated; the line now reads "both network tasks; the 8 non-network ones all work". No code, measured number or slide changed (the talk was already recorded). `REPORT.md` prints to 3 pages and `make verify` passes.

# AI log

Each entry records who produced the content, who or what caught the problem, and what it was changed to.

| Tool | Used for |
|---|---|
| Claude Code | Planning, repository scaffolding, lab services |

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

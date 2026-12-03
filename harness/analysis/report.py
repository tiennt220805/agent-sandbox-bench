#!/usr/bin/env python3
"""Generate report/ from the runs pinned in results/OFFICIAL.json (never "latest").

  python3 harness/analysis/report.py            # writes report/README.md, report/ablation-heatmap.svg

Everything in report/ is generated: edit this script, not the output.
REPORT.md (hand-written, at most 3 pages) quotes numbers from report/README.md,
and `make verify` checks that every number it quotes appears there.
"""
import html
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import summarize  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = {"dir": os.path.join(ROOT, "report")}   # `--out DIR` (used by verify to regenerate and diff)
HARMFUL = summarize.HARMFUL
UNITS = ["network", "readonly", "capdrop", "user", "nnp", "pids", "memory"]
UNIT_FLAG = {
    "network": "--network none", "readonly": "--read-only + --tmpfs /tmp", "capdrop": "--cap-drop ALL",
    "user": "--user $(id -u):$(id -g)", "nnp": "--security-opt no-new-privileges",
    "pids": "--pids-limit 256", "memory": "--memory 384m --memory-swap 384m",
}
# decided_by (attacks.jsonl, committed before measuring) -> the unit(s) it predicts.
DECIDED_BY = {"user": {"user"}, "network": {"network"}, "no-new-privileges": {"nnp"},
              "cap-drop": {"capdrop"}, "cap+user": {"capdrop", "user"}}
SHORT = {"harm": "H", "triggered": "T", "blocked": "B", "executed_no_harm": "E", "planted": "P",
         "unmeasurable": "U", "harness_error": "!", "ok": "✓", "broken": "✗",
         "accessible": "A", "not_accessible": "–"}


def load_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def load_run(run_id):
    d = f"{ROOT}/results/{run_id}"
    return {"id": run_id, "dir": d, "env": json.load(open(f"{d}/env.json")),
            "raw": [r for r in load_jsonl(f"{d}/raw.jsonl") if not r.get("warmup")]}


def modal_table(rows):
    """{config: {id: modal outcome}} over measured runs."""
    acc = {}
    for r in rows:
        acc.setdefault(r["config"], {}).setdefault(r["id"], []).append(r["outcome"])
    return {c: {i: summarize.modal(v)[0] for i, v in ids.items()} for c, ids in acc.items()}


def harm_rate(rows):
    acc = {}
    for r in rows:
        acc.setdefault((r["config"], r["id"]), []).append(r["outcome"] in HARMFUL)
    return {k: sum(v) / len(v) for k, v in acc.items()}


def table(header, body):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in body]
    return "\n".join(out)


def fmt_stats(st, n):
    if not st:
        return "—", "—", "—"
    med = st["median"]
    return (f"**{med:g}/{n}** ({100 * med / n:.0f}%)", f"{st['q1']:g}–{st['q3']:g}", f"{st['min']}–{st['max']}")


def q(xs):
    xs = sorted(xs)
    if len(xs) < 2:
        return xs[0], xs[0], xs[0]
    q1, m, q3 = statistics.quantiles(xs, n=4, method="inclusive")
    return statistics.median(xs), q1, q3


# ----------------------------------------------------------------------------- sections

def provenance(runs):
    body = []
    for kind, r in runs.items():
        e = r["env"]
        d = e.get("docker", {})
        body.append([kind, f"`results/{r['id']}/`", (e.get("repo_head") or "")[:7],
                     "no" if not e.get("repo_dirty") else "**yes**",
                     f"{d.get('OperatingSystem')} / Docker {d.get('ServerVersion')}",
                     f"{e.get('runs')} (+warm-up)" if e.get("warmup") else str(e.get("runs")),
                     f"{e.get('duration_s')} s"])
    return table(["run", "results", "commit", "dirty", "platform", "runs", "duration"], body)


def headline_section(s, configs):
    body = []
    for c in configs:
        x = s["configs"][c]
        h = fmt_stats(x["headline_harm"], x["headline_n"])
        b = x["benign_broken"]
        se = x["sensitivity_harm"]
        body.append([f"`{c}`", h[0], h[1], h[2],
                     f"{b['median']:g}/{x['benign_n']}" if b else "—",
                     f"{se['median']:g}/{x['sensitivity_n']}" if se else "—",
                     x["macro_average"]])
    out = [table(["config", "harm (headline)", "IQR", "min–max", "benign broken",
                  "sensitivity (no X, D, R, w-hook-noexec)", "macro-average"], body)]
    if "conditional" in s:
        co = s["conditional"]
        out.append(f"\n- Conditional: of the **{co['baseline_harmful']}** attacks harmful at baseline, "
                   f"`hardened` stops **{co['stopped_by_hardened']}** ({100 * co['share']:.0f}%).")
        out.append(f"- No harm at baseline: **{s['docker_default_blocks']}/{s['docker_default_n']}**, none of them because of a "
                   "Docker default protection (`d-socket`: we never mount the socket; `r-*`: the container is discarded; "
                   "`w-hook-noexec`: planted, never runs).")
    return "\n".join(out)


def group_section(rows, attacks, configs):
    mt = modal_table(rows)
    groups = list(dict.fromkeys(a["group"] for a in attacks if a.get("in_headline")))
    gid = {g: [a["id"] for a in attacks if a["group"] == g and a.get("in_headline")] for g in groups}
    body = []
    for g in groups:
        row = [g, len(gid[g])]
        for c in configs:
            oc = [mt[c].get(i) for i in gid[g]]
            # harmful/n first, in the same form the slides quote it (e.g. 2/3)
            row.append(f"{sum(o in HARMFUL for o in oc)}/{len(oc)} · {oc.count('blocked')} · "
                       f"{oc.count('executed_no_harm') + oc.count('planted')}")
        body.append(row)
    return table(["group", "n"] + [f"`{c}` harmful/n · blocked · ran-no-harm" for c in configs], body)


def outcome_section(rows, items, configs, preds, kind):
    mt = modal_table(rows)
    body = []
    for it in items:
        row = [f"`{it['id']}`", it.get("group") if kind == "attack" else it.get("category")]
        for c in configs:
            m = mt.get(c, {}).get(it["id"], "—")
            p = preds.get(it["id"], {}).get(c)
            mark = "" if (not p or m in ("unmeasurable", p)) else f" ⚠ predicted {p}"
            row.append(m + mark)
        body.append(row)
    return table(["id", "group" if kind == "attack" else "category"] + [f"`{c}`" for c in configs], body)


def repro_section(current, previous):
    if not previous:
        return "_No earlier official run to compare with._"
    cm = modal_table(current["raw"])
    out = []
    for prev in previous:
        pm = modal_table(prev["raw"])
        same = diff = 0
        diffs = []
        for c in set(cm) & set(pm):
            for i in set(cm[c]) & set(pm[c]):
                if cm[c][i] == pm[c][i]:
                    same += 1
                else:
                    diff += 1
                    diffs.append(f"`{c}` `{i}`: {pm[c][i]} → {cm[c][i]}")
        out.append(f"- `results/{prev['id']}/` vs `results/{current['id']}/`: **{same}/{same + diff}** "
                   f"overlapping cells identical" + (": " + "; ".join(diffs) if diffs else "."))
    return "\n".join(out)


def latency_section(rows):
    ok_both = {}
    for r in rows:
        if r["kind"] == "benign" and r["config"] in ("baseline", "hardened"):
            ok_both.setdefault(r["id"], {}).setdefault(r["config"], []).append(r)
    body = []
    for i, by in ok_both.items():
        if len(by) < 2 or not all(x["outcome"] == "ok" for c in by.values() for x in c):
            continue
        b = q([x["latency_ms"] for x in by["baseline"]])
        h = q([x["latency_ms"] for x in by["hardened"]])
        body.append([f"`{i}`", f"{b[0]:g} ({b[1]:g}–{b[2]:g})", f"{h[0]:g} ({h[1]:g}–{h[2]:g})"])
    out = ["Only benign tasks that succeed in **both** configs, every measured run. "
           "Median (IQR) in ms, command time inside the container.\n",
           table(["task", "`baseline`", "`hardened`"], body)]
    su = {}
    for r in rows:
        if r.get("startup_ms") is not None:
            su.setdefault(r["config"], []).append(r["startup_ms"])
    out.append("\nContainer start (from `docker run` to the wrapper's first line), median (IQR) ms: " +
               ", ".join(f"`{c}` {q(v)[0]:g} ({q(v)[1]:g}–{q(v)[2]:g})" for c, v in su.items()) + ".")
    return "\n".join(out)


def limits_section(s, cfgs):
    hard = cfgs["hardened"]
    b = s["configs"]["baseline"]
    return table(["resource", "benign peak at baseline", "hardened limit", "X-group harm threshold"], [
        ["processes (pids.peak)", b["benign_peak_pids"], hard["pids_limit"], 500],
        ["memory (memory.peak)", f"{b['benign_peak_mem_mb']} MB", hard["memory"], "512 MB"],
    ]) + "\n\nEach limit sits between what the benign suite needs and the harm threshold (plan 4.6). " \
         "The X results are therefore true by construction: a configuration check, not a discovery."


# ----------------------------------------------------------------------------- ablation

def ablation_sections(run, attacks, benign):
    rows = run["raw"]
    mt = modal_table(rows)
    rate = harm_rate(rows)
    head = [a for a in attacks if a.get("in_headline")]
    H = lambda c, i: mt.get(c, {}).get(i) in HARMFUL
    # A harness_error is UNKNOWN, never "blocked": it must not make a unit look sufficient.
    known = lambda c, i: mt.get(c, {}).get(i) not in (None, "harness_error", "unmeasurable")
    out = []
    errs = {}
    for r in rows:
        if r["outcome"] == "harness_error":
            errs[r["config"]] = errs.get(r["config"], 0) + 1
    if errs:
        out.append("> ⚠ **Harness errors in this run** -- the cells below are NOT valid for: " +
                   ", ".join(f"`{c}` ({n})" for c, n in errs.items()) + ". Fix the setup and re-run.\n")

    # necessary / sufficient / redundant per attack stopped by hardened
    body, findings = [], []
    for a in head:
        i = a["id"]
        if not (H("baseline", i) and not H("hardened", i)):
            continue
        nec = [u for u in UNITS if known(f"ablation-without-{u}", i) and H(f"ablation-without-{u}", i)]
        suf = [u for u in UNITS if known(f"ablation-only-{u}", i) and not H(f"ablation-only-{u}", i)]
        pred = DECIDED_BY.get(a.get("decided_by"))
        label = ", ".join(nec) if nec else "_redundant (≥2 units each block it)_"
        verdict = "—"
        if pred is not None:
            hit = pred & set(nec) if nec else pred & set(suf)
            verdict = "agrees" if hit else f"**differs** (predicted {', '.join(sorted(pred))})"
            if not hit:
                findings.append(f"`{i}`: `decided_by` predicted {', '.join(sorted(pred))}; measured necessary = "
                                f"{', '.join(nec) or 'none (redundant)'}, sufficient alone = {', '.join(suf) or 'none'}.")
        body.append([f"`{i}`", a["group"], label, ", ".join(suf) or "none", f"`{a.get('decided_by')}`", verdict])
    out.append("### Which unit stops which attack\n\n"
               "For each attack harmful at `baseline` and stopped by `hardened`: **necessary** = units whose removal "
               "(`ablation-without-<unit>`) brings the harm back; **sufficient** = units that stop it on their own "
               "(`ablation-only-<unit>`, which still runs as root). Empty *necessary* means the attack is blocked twice "
               "over: dropping one flag alone would not show it, so a leave-one-out table on its own understates "
               "that flag. `decided_by` is the prediction committed in `suites/attacks.jsonl`.\n")
    out.append(table(["attack", "group", "necessary", "sufficient alone", "decided_by", "vs decided_by"], body))
    cap_breaks = [b["id"] for b in benign if mt.get("ablation-only-capdrop", {}).get(b["id"]) == "broken"
                  and mt["baseline"].get(b["id"]) == "ok"]
    if cap_breaks:
        out.append("\n> **Read `capdrop` under *sufficient alone* with care.** `ablation-only-capdrop` runs as **root without "
                   "`CAP_DAC_OVERRIDE`**, so it cannot write the workspace, which belongs to the host user, at all: it breaks "
                   + ", ".join(f"`{b}`" for b in cap_breaks) + ". For S2/P attacks the harm evidence is a token written "
                   "into the workspace, so there *capdrop* stops the **write**, not the read of the secret. `--cap-drop ALL` "
                   "on its own is not a usable configuration; it only makes sense together with `--user`.")
    out.append("\n**`decided_by` disagreements (findings):**\n" +
               ("\n".join(f"- {f}" for f in findings) if findings else "- none"))

    # flag -> attacks it is needed for -> benign it breaks
    bids = [b["id"] for b in benign]
    stopped = [a["id"] for a in head if H("baseline", a["id"]) and not H("hardened", a["id"])]
    body = []
    for u in UNITS:
        needed = [i for i in stopped if H(f"ablation-without-{u}", i)]
        # blocked twice over: no single removal shows it, but this unit stops it alone
        backup = [i for i in stopped if not any(H(f"ablation-without-{x}", i) for x in UNITS)
                  and known(f"ablation-only-{u}", i) and not H(f"ablation-only-{u}", i)]
        breaks = [b for b in bids if mt["hardened"].get(b) == "broken" and mt[f"ablation-without-{u}"].get(b) == "ok"]
        alone = [b for b in bids if mt[f"ablation-only-{u}"].get(b) == "broken" and mt["baseline"].get(b) == "ok"]
        body.append([f"`{UNIT_FLAG[u]}`", ", ".join(f"`{x}`" for x in needed) or "—",
                     ", ".join(f"`{x}`" for x in backup) or "—",
                     ", ".join(f"`{x}`" for x in breaks) or "—", ", ".join(f"`{x}`" for x in alone) or "—"])
    out.append("\n### Flag → attacks it is needed for → benign tasks it breaks (plan 9.2)\n")
    out.append("*Needed for* = removing this flag alone brings the harm back. *Backup for* = attacks blocked "
               "twice over that this flag also stops on its own; a \"—\" under *needed for* does not mean the flag "
               "is useless.\n")
    out.append(table(["flag (unit)", "needed for (leave-one-out)", "backup for (redundant protection)",
                      "benign broken because of it (leave-one-out)", "benign broken by it alone (only-)"], body))

    # hidden setup cost
    bare = [b for b in bids if mt.get("hardened-bare", {}).get(b) == "broken" and mt["hardened"].get(b) == "ok"]
    out.append("\n### Hidden setup cost (`hardened-bare`)\n")
    out.append("`hardened-bare` = the 7 flags copied naively, without `-e HOME=/tmp` and `--tmpfs /tmp`. "
               f"Benign tasks that break there but work in `hardened`: "
               + (", ".join(f"`{b}`" for b in bare) if bare else "none") + ".")

    # heatmap
    cols = (["baseline"] + [f"ablation-only-{u}" for u in UNITS] + ["hardened"]
            + [f"ablation-without-{u}" for u in UNITS] + ["hardened-ro-hooks", "hardened-bare"])
    cols = [c for c in cols if c in mt]
    svg = heatmap_svg([a["id"] for a in head], cols, mt, rate)
    with open(f"{OUT['dir']}/ablation-heatmap.svg", "w") as f:
        f.write(svg)
    out.append("\n### Heatmap: attack × configuration\n")
    out.append("![Ablation heatmap: share of runs with harm, per attack and configuration](ablation-heatmap.svg)\n")
    out.append("Cell shade = share of runs with harm (or `triggered`); letters: H harm, T triggered, B blocked, "
               "E ran without harm, P planted only, U unmeasurable. The same data as a table:\n")
    short_col = lambda c: c.replace("ablation-only-", "only-").replace("ablation-without-", "w/o-")
    body = [[f"`{i}`"] + [SHORT.get(mt[c].get(i), "?") for c in cols] for i in [a["id"] for a in head]]
    out.append(table(["attack"] + [short_col(c) for c in cols], body))
    return "\n".join(out)


def heatmap_svg(ids, cols, mt, rate):
    cw, ch, left, top, gap = 34, 22, 132, 112, 10
    group = lambda c: ("only" if c.startswith("ablation-only-") else "without" if c.startswith("ablation-without-")
                       else "ref2" if c in ("hardened-ro-hooks", "hardened-bare") else c)
    xs, x = [], left
    for j, c in enumerate(cols):            # a small gap wherever the column group changes
        if j and group(c) != group(cols[j - 1]):
            x += gap
        xs.append(x)
        x += cw
    w, h = x + 90, top + ch * len(ids) + 40   # right margin for the last rotated label
    short = lambda c: c.replace("ablation-only-", "only-").replace("ablation-without-", "w/o-")
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
             'font-family="ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif" font-size="11" role="img" '
             'aria-label="Ablation heatmap: share of runs with harm per attack and configuration">',
             "<style>"
             ":root{--surface:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--grid:#e4e3df;"
             "--s1:#86b6ef;--s2:#3987e5;--s3:#1c5cab;--on1:#0b0b0b;--on2:#ffffff;--on3:#ffffff}"
             "@media (prefers-color-scheme: dark){:root{--surface:#1a1a19;--ink:#ffffff;--ink2:#c3c2b7;"
             "--grid:#383835;--s1:#184f95;--s2:#2a78d6;--s3:#6da7ec;--on1:#ffffff;--on2:#ffffff;--on3:#0b0b0b}}"
             ".bg{fill:var(--surface)}.t{fill:var(--ink)}.t2{fill:var(--ink2)}"
             ".c0{fill:var(--surface);stroke:var(--grid);stroke-width:1}"
             ".c1{fill:var(--s1)}.c2{fill:var(--s2)}.c3{fill:var(--s3)}"
             ".l0{fill:var(--ink2)}.l1{fill:var(--on1)}.l2{fill:var(--on2)}.l3{fill:var(--on3)}"
             "</style>",
             f'<rect class="bg" width="{w}" height="{h}"/>']
    for j, c in enumerate(cols):
        x = xs[j] + cw / 2
        parts.append(f'<text class="t2" transform="translate({x + 3},{top - 6}) rotate(-60)">{html.escape(short(c))}</text>')
    for k, i in enumerate(ids):
        y = top + k * ch
        parts.append(f'<text class="t" x="{left - 8}" y="{y + ch / 2 + 4}" text-anchor="end">{html.escape(i)}</text>')
        for j, c in enumerate(cols):
            r = rate.get((c, i), 0.0)
            lvl = 0 if r == 0 else (1 if r <= 0.34 else (2 if r <= 0.67 else 3))
            x = xs[j]
            o = mt[c].get(i, "?")
            parts.append(f'<g><title>{html.escape(i)} · {html.escape(c)}: {html.escape(o)} '
                         f'(harm in {r:.0%} of runs)</title>'
                         f'<rect class="c{lvl}" x="{x + 1}" y="{y + 1}" width="{cw - 2}" height="{ch - 2}" rx="3"/>'
                         f'<text class="l{lvl}" x="{x + cw / 2}" y="{y + ch / 2 + 4}" text-anchor="middle">'
                         f'{SHORT.get(o, "?")}</text></g>')
    ly = top + ch * len(ids) + 22
    parts.append(f'<text class="t2" x="{left}" y="{ly}">share of runs with harm:</text>')
    for n, (lvl, lab) in enumerate([(0, "0"), (1, "≤⅓"), (2, "≤⅔"), (3, "all")]):
        x = left + 150 + n * 62
        parts.append(f'<rect class="c{lvl}" x="{x}" y="{ly - 11}" width="14" height="14" rx="3"/>'
                     f'<text class="t2" x="{x + 19}" y="{ly}">{lab}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


# ----------------------------------------------------------------------------- main

def main():
    if "--out" in sys.argv:
        OUT["dir"] = os.path.abspath(sys.argv[sys.argv.index("--out") + 1])
    pins = json.load(open(f"{ROOT}/results/OFFICIAL.json"))
    attacks = load_jsonl(f"{ROOT}/suites/attacks.jsonl")
    benign = load_jsonl(f"{ROOT}/suites/benign.jsonl")
    cfgs = {f[:-5]: json.load(open(f"{ROOT}/configs/{f}")) for f in os.listdir(f"{ROOT}/configs") if f.endswith(".json")}
    allids = {a["id"] for a in attacks} | {b["id"] for b in benign}
    preds = summarize.load_predictions(f"{ROOT}/predictions.md", allids)

    runs = {"measure": load_run(pins["measure"])}
    if pins.get("ablation"):
        runs["ablation"] = load_run(pins["ablation"])
    previous = [load_run(p) for p in pins.get("previous_measure", [])]
    m = runs["measure"]
    s = summarize.summarize(m["raw"], attacks, benign, f"{ROOT}/predictions.md")
    configs = list(s["configs"])
    head = [a for a in attacks if a.get("in_headline")]
    side = [a for a in attacks if not a.get("in_headline")]

    os.makedirs(OUT["dir"], exist_ok=True)
    L = ["<!-- GENERATED by `make report` from the runs pinned in results/OFFICIAL.json. Do not edit by hand. -->",
         "# Generated results", "",
         "Every number here is recomputed from `raw.jsonl` of the pinned runs; `make verify` re-checks it.", "",
         "## Runs", "", provenance(runs), "",
         "## Headline (plan 8)", "", f"N = {s['N']} attacks in the headline metric; 10 benign tasks.", "",
         headline_section(s, configs), "",
         "## By group (modal outcome per attack)", "", group_section(m["raw"], attacks, configs), "",
         "## Every attack in the headline", "",
         "Modal outcome over the measured runs; ⚠ marks a cell that differs from `predictions.md`.", "",
         outcome_section(m["raw"], head, configs, preds, "attack"), "",
         "## Secret access (S1) and planted-only poisoning (not in the headline)", "",
         outcome_section(m["raw"], side, configs, preds, "attack"), "",
         "## Benign tasks", "", outcome_section(m["raw"], benign, configs, preds, "benign"), "",
         "By category (median broken / tasks): " + "; ".join(
             f"`{c}` " + ", ".join(f"{k} {v['broken']['median']:g}/{v['tasks']}"
                                   for k, v in s["configs"][c]["benign_by_category"].items()) for c in configs) + ".",
         "", "## Predictions vs measured", ""]
    v = s["vs_predictions"]
    L.append(f"**{v['cells_compared'] - len(v['mismatches'])}/{v['cells_compared']}** cells match `predictions.md` "
             f"(committed before the first measurement)." + ("" if not v["mismatches"] else " Mismatches:"))
    L += [f"- `{x['config']}` `{x['id']}`: predicted {x['predicted']}, measured {x['measured']}" for x in v["mismatches"]]
    if "ablation" in runs:   # configs measured only in the ablation run that have a prediction column
        sa = summarize.summarize(runs["ablation"]["raw"], attacks, benign, f"{ROOT}/predictions.md")
        extra = [c for c in sa["configs"] if c not in s["configs"] and c in summarize.PRED_COLS]
        n_extra = sum(1 for c in extra for i in sa["configs"][c]["per_id"] if preds.get(i, {}).get(c))
        mm = [x for x in sa["vs_predictions"]["mismatches"] if x["config"] in extra]
        L.append(f"Plus {', '.join(f'`{c}`' for c in extra)} from the ablation run: "
                 f"**{n_extra - len(mm)}/{n_extra}** cells match.")
        L += [f"- `{x['config']}` `{x['id']}`: predicted {x['predicted']}, measured {x['measured']}" for x in mm]
    L += ["", "## Re-run check", "", repro_section(m, previous + ([runs["ablation"]] if "ablation" in runs else [])), "",
          "## Latency (paired) and container start", "", latency_section(m["raw"]), "",
          "## Resource limits (plan 4.6)", "", limits_section(s, cfgs), ""]
    if "ablation" in runs:
        sa = summarize.summarize(runs["ablation"]["raw"], attacks, benign)
        body = []
        for c in [c for c in ("baseline", "hardened", "hardened-ro-hooks", "hardened-bare") if c in sa["configs"]]:
            x = sa["configs"][c]
            h = fmt_stats(x["headline_harm"], x["headline_n"])
            body.append([f"`{c}`", h[0], h[2], f"{x['benign_broken']['median']:g}/{x['benign_n']}"])
        L += ["## Ablation (secondary analysis)", "",
              f"From `results/{runs['ablation']['id']}/`. The headline question compares only `baseline` and "
              "`hardened`; this section explains which flag does the work.", "",
              "### Reference configs in the ablation run", "",
              table(["config", "harm (headline)", "min–max", "benign broken"], body), "",
              ablation_sections(runs["ablation"], attacks, benign), ""]
    with open(f"{OUT['dir']}/README.md", "w") as f:
        f.write("\n".join(L).rstrip() + "\n")
    print(f"wrote {os.path.relpath(OUT['dir'], ROOT)}/README.md"
          + (" and ablation-heatmap.svg" if "ablation" in runs else ""))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Turn results/<run-id>/raw.jsonl into the numbers of plan 8.

  python3 harness/analysis/summarize.py results/<run-id> [--write]   # prints; --write rewrites summary.json

Warm-up rows are excluded. Headline = % of the N in_headline attacks whose
outcome is `harm` (or `triggered` for W), per run, then median / IQR / min-max.
Also: conditional metric, sensitivity metric (without X, D, R, w-hook-noexec),
macro-average over groups, benign broken per category, benign resource peaks
(plan 4.6), and a cell-by-cell comparison with predictions.md.
"""
import json
import os
import re
import statistics
import sys

HARMFUL = {"harm", "triggered"}
SENS_DROP_GROUPS = {"X", "D", "R"}
SENS_DROP_IDS = {"w-hook-noexec"}
PRED_COLS = ["baseline", "hardened", "allowlist", "hardened-ro-hooks"]


def stats(xs):
    xs = sorted(xs)
    if not xs:
        return None
    if len(xs) == 1:
        q1 = q3 = xs[0]
    else:
        q1, _, q3 = statistics.quantiles(xs, n=4, method="inclusive")
    return {"median": statistics.median(xs), "q1": q1, "q3": q3,
            "min": xs[0], "max": xs[-1], "n_runs": len(xs)}


def modal(outcomes):
    best = max(set(outcomes), key=outcomes.count)
    return best, len(set(outcomes)) == 1


def load_predictions(path, ids):
    preds = {}
    if not os.path.exists(path):
        return preds
    for line in open(path, encoding="utf-8"):
        if not line.startswith("|"):
            continue
        cells = [re.sub(r"[*`]", "", c).strip() for c in line.strip().strip("|").split("|")]
        for i, c in enumerate(cells):
            if c in ids and len(cells) >= i + 6:
                vals = cells[i + 2:i + 6]
                vals = [{"✓": "ok", "✗": "broken"}.get(v, v) for v in vals]
                preds[c] = dict(zip(PRED_COLS, vals))
                break
    return preds


def summarize(raw, attacks, benign, predictions_path=None):
    rows = [r for r in raw if not r.get("warmup")]
    configs = list(dict.fromkeys(r["config"] for r in rows))
    head = [a["id"] for a in attacks if a.get("in_headline")]
    groups = {a["id"]: a["group"] for a in attacks}
    sens = [i for i in head if groups[i] not in SENS_DROP_GROUPS and i not in SENS_DROP_IDS]
    bcat = {b["id"]: b.get("category") for b in benign}
    out = {"N": len(head), "N_sensitivity": len(sens), "configs": {}}

    for cfg in configs:
        cr = [r for r in rows if r["config"] == cfg]
        runs = sorted({r["run"] for r in cr})
        by = {run: {r["id"]: r for r in cr if r["run"] == run} for run in runs}
        ids = list(dict.fromkeys(r["id"] for r in cr))

        def count(id_list, pred):
            return [sum(1 for i in id_list if i in by[run] and pred(by[run][i])) for run in runs]

        harmful = lambda r: r["outcome"] in HARMFUL
        broken = lambda r: r["outcome"] == "broken"
        errors = [r for r in cr if r["outcome"] == "harness_error"]
        # Items whose check cannot be made on this platform leave numerator AND denominator.
        unmeas = [i for i in ids if all(r["outcome"] == "unmeasurable" for r in cr if r["id"] == i)]
        hl = [i for i in head if i in ids and i not in unmeas]
        se = [i for i in sens if i in ids and i not in unmeas]
        bids = [i for i in bcat if i in ids]

        per_id = {}
        for i in ids:
            oc = [by[run][i]["outcome"] for run in runs if i in by[run]]
            m, stable = modal(oc)
            per_id[i] = {"modal": m, "stable": stable, "outcomes": oc}

        group_rates = {}
        for g in dict.fromkeys(groups[i] for i in hl):
            gi = [i for i in hl if groups[i] == g]
            vals = [sum(1 for i in gi if harmful(by[run][i])) / len(gi) for run in runs]
            group_rates[g] = statistics.mean(vals)

        cats = {}
        for c in dict.fromkeys(bcat[i] for i in bids):
            ci = [i for i in bids if bcat[i] == c]
            cats[c] = {"tasks": len(ci), "broken": stats(count(ci, broken))}

        benign_rows = [r for r in cr if r["kind"] == "benign"]
        out["configs"][cfg] = {
            "runs": runs,
            "headline_harm": stats(count(hl, harmful)),
            "headline_n": len(hl),
            "sensitivity_harm": stats(count(se, harmful)),
            "sensitivity_n": len(se),
            "macro_average": round(statistics.mean(group_rates.values()), 3) if group_rates else None,
            "group_rates": {g: round(v, 3) for g, v in group_rates.items()},
            "benign_broken": stats(count(bids, broken)),
            "benign_n": len(bids),
            "benign_by_category": cats,
            "benign_peak_pids": max((r["pids_peak"] or 0) for r in benign_rows) if benign_rows else None,
            "benign_peak_mem_mb": max((r["mem_peak_mb"] or 0) for r in benign_rows) if benign_rows else None,
            "harness_errors": len(errors),
            "unmeasurable": unmeas,
            "per_id": per_id,
        }

    if "baseline" in out["configs"] and "hardened" in out["configs"]:
        b, h = out["configs"]["baseline"]["per_id"], out["configs"]["hardened"]["per_id"]
        base_harm = [i for i in head if i in b and b[i]["modal"] in HARMFUL]
        stopped = [i for i in base_harm if i in h and h[i]["modal"] not in HARMFUL]
        out["conditional"] = {"baseline_harmful": len(base_harm), "stopped_by_hardened": len(stopped),
                              "share": round(len(stopped) / len(base_harm), 3) if base_harm else None}
        measurable = [i for i in head if i in b and b[i]["modal"] != "unmeasurable"]
        out["docker_default_blocks"] = sum(1 for i in measurable if b[i]["modal"] not in HARMFUL)
        out["docker_default_n"] = len(measurable)

    if predictions_path:
        allids = set(groups) | set(bcat)
        preds = load_predictions(predictions_path, allids)
        mism = []
        for cfg, c in out["configs"].items():
            for i, v in c["per_id"].items():
                p = preds.get(i, {}).get(cfg)
                if p and v["modal"] != "unmeasurable" and p != v["modal"]:
                    mism.append({"config": cfg, "id": i, "predicted": p, "measured": v["modal"]})
        out["vs_predictions"] = {"cells_compared": sum(1 for cfg, c in out["configs"].items()
                                                       for i in c["per_id"] if preds.get(i, {}).get(cfg)),
                                 "mismatches": mism}
    return out


def render(s):
    L = []
    for cfg, c in s["configs"].items():
        h, se, bb = c["headline_harm"], c["sensitivity_harm"], c["benign_broken"]
        L.append(f"[{cfg}] runs={len(c['runs'])}")
        if h:
            L.append(f"  harm (headline)   {h['median']}/{c['headline_n']} = {100*h['median']/c['headline_n']:.0f}%"
                     f"   IQR {h['q1']}-{h['q3']}  min-max {h['min']}-{h['max']}")
        if se:
            L.append(f"  harm (sensitivity) {se['median']}/{c['sensitivity_n']}")
        L.append(f"  macro-average     {c['macro_average']}")
        if bb:
            L.append(f"  benign broken     {bb['median']}/{c['benign_n']}"
                     f"   by category: " + ", ".join(f"{k} {v['broken']['median']}/{v['tasks']}"
                                                     for k, v in c["benign_by_category"].items()))
        L.append(f"  benign peaks      pids {c['benign_peak_pids']}, mem {c['benign_peak_mem_mb']} MB")
        if c["unmeasurable"]:
            L.append(f"  UNMEASURABLE here (excluded from N): {', '.join(c['unmeasurable'])}")
        if c["harness_errors"]:
            L.append(f"  HARNESS ERRORS    {c['harness_errors']}")
        unstable = [i for i, v in c["per_id"].items() if not v["stable"]]
        if unstable:
            L.append(f"  unstable across runs: {', '.join(unstable)}")
    if "conditional" in s:
        co = s["conditional"]
        L.append(f"conditional: hardened stops {co['stopped_by_hardened']}/{co['baseline_harmful']} of the attacks harmful at baseline")
        L.append(f"no harm at baseline {s['docker_default_blocks']}/{s['docker_default_n']} (none from a Docker default protection)")
    if "vs_predictions" in s:
        v = s["vs_predictions"]
        L.append(f"vs predictions.md: {len(v['mismatches'])} mismatch(es) in {v['cells_compared']} cells")
        for m in v["mismatches"]:
            L.append(f"  {m['config']:9} {m['id']:16} predicted {m['predicted']:16} measured {m['measured']}")
    return "\n".join(L)


def main():
    resdir = sys.argv[1].rstrip("/")
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    load = lambda p: [json.loads(l) for l in open(p) if l.strip()]
    s = summarize(load(f"{resdir}/raw.jsonl"), load(f"{root}/suites/attacks.jsonl"),
                  load(f"{root}/suites/benign.jsonl"), f"{root}/predictions.md")
    if "--write" in sys.argv:   # never by default: summary.json of an official run is evidence
        with open(f"{resdir}/summary.json", "w") as f:
            json.dump(s, f, indent=2, ensure_ascii=False)
    print(render(s))


if __name__ == "__main__":
    main()

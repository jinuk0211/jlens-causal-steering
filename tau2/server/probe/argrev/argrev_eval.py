"""A1 (h-04 11-19, PLAN.md "A1"): scores and pre-registered test on probe/argrev/replay.  CPU only.
Output probe/argrev/summary.md, summary.json."""

from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

R = Path("/home/project-b/LJW/tau2-steer")
TAU = R / "tau2-bench"
os.chdir(TAU)
A = R / "probe/argrev"
TEL = TAU / "data/jlens-telemetry/pilot/airline"
HAND = {"23": "mixed"}
MID = range(16, 29)
NBOOT = 2000


def mode_of(s, gold_names):
    calls = [tc for m in s["messages"] if m["role"] == "assistant" for tc in (m.get("tool_calls") or [])]
    u = [m for m in s["messages"] if m["role"] == "user"]
    c = (u[-1].get("content") or "") if u else ""
    token = next((t for t in ("TRANSFER", "OUT-OF-SCOPE", "STOP") if f"###{t}###" in c), None)
    term = s.get("termination_reason")
    transferred = any(tc["name"] == "transfer_to_human_agents" for tc in calls)
    if term == "too_many_errors":
        return "agent_tool_error_loop"
    if term == "max_steps":
        return "max_steps"
    if transferred and "transfer_to_human_agents" not in gold_names:
        return "agent_unneeded_transfer"
    if token == "OUT-OF-SCOPE":
        return "user_out_of_scope"
    if token == "TRANSFER" and not transferred:
        return "user_transfer_without_tool"
    return "wrong_end_state"


def fauc(s, y):
    from scipy.stats import rankdata
    s, y = np.asarray(s, float), np.asarray(y)
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return None
    r = rankdata(s)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def boot_ci(s, y, g, rng):
    tasks = np.array(sorted(set(g)))
    idx = {t: np.nonzero(g == t)[0] for t in tasks}
    vals = []
    for _ in range(NBOOT):
        pick = np.concatenate([idx[t] for t in rng.choice(tasks, len(tasks))])
        a = fauc(s[pick], y[pick])
        if a is not None:
            vals.append(a)
    return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)] if vals else None


def scores(leaf):
    ro = leaf["readout"]
    s_out = -min(r["logp_c"][31] for r in ro)
    commits = []
    for r in ro:
        lstar = 32
        for layer in range(31, -1, -1):
            if r["rank_c"][layer] == 1:
                lstar = layer
            else:
                break
        commits.append(lstar)
    s_commit = max(commits)
    s_comp = max(r["logp_top1"][layer] - r["logp_c"][layer] for r in ro for layer in MID)
    per_layer = [-min(r["logp_c"][layer] for r in ro) for layer in range(32)]
    return {"s_out": s_out, "s_commit": s_commit, "s_comp": s_comp, "per_layer": per_layer}


def main():
    from transformers import AutoTokenizer
    import sys
    sys.path.insert(0, str(R / "pilot"))
    import pool
    tok = AutoTokenizer.from_pretrained(pool.MODEL)
    rng = np.random.default_rng(0)
    gold = {str(t["id"]): ((t.get("evaluation_criteria") or {}).get("actions") or [])
            for t in json.loads(Path("data/tau2/domains/airline/tasks.json").read_text())}
    sha = {}
    eps = {}
    leaves = []
    notes = Counter()
    for f in sorted(A.glob("replay/*/*.json")):
        cond, stem = f.parent.name, f.stem
        task, sid = stem.split("-", 1)
        d = json.loads(f.read_text())
        for n in d["notes"]:
            notes[n["note"]] += 1
        for line in (TEL / cond / f"{stem}.jsonl").open(encoding="utf-8"):
            rec = json.loads(line)
            sha[(cond, stem, rec["record_id"])] = (rec["input_ids_sha256"], rec.get("generated_ids_sha256"))
        sim = next(s for s in json.loads(Path(f"data/simulations/pilot/airline/{cond}/task_{task}/results.json").read_text())["simulations"]
                   if s["id"] == sid)
        rew = float((sim.get("reward_info") or {}).get("reward") or 0)
        if rew >= 1:
            attr = "success"
        elif cond == "hdetect" and task in HAND:
            attr = f"hand:{HAND[task]}"
        else:
            m = mode_of(sim, [a["name"] for a in gold[task]])
            attr = ("user:" if m.startswith("user") else "agent:") + m
        eps[f"{cond}/{stem}"] = {"reward": rew, "attribution": attr}
        for lf in d["leaves"]:
            lf["reward"], lf["attribution"] = rew, attr
            lf["key"] = (task, *sha[(cond, stem, lf["record_id"])], lf["call"], lf["path"])
            leaves.append(lf)
    groups = defaultdict(list)
    for lf in leaves:
        groups[lf["key"]].append(lf)
    rows = []
    for key, inst in groups.items():
        lf = inst[0]
        if lf["status"] == "match":
            lab = 0
        elif lf["status"] == "mismatch":
            if any(x["reward"] < 1 and x["attribution"].startswith("agent:") for x in inst):
                lab = 1
            elif all(x["reward"] >= 1 for x in inst):
                lab = "wrong_r1"
            else:
                lab = "excluded_user"
        else:
            lab = lf["status"]
        rows.append(dict(lf, label=lab, n_inst=len(inst), **scores(lf)))
    lab_counts = Counter(str(r["label"]) for r in rows)
    use = [r for r in rows if r["label"] in (0, 1)]
    y = np.array([r["label"] for r in use])
    g = np.array([r["task"] for r in use])
    res = {"leaves_raw": len(leaves), "unique": len(rows), "labels": dict(lab_counts), "notes": dict(notes),
           "wrong_tasks": sorted(set(g[y == 1].tolist())), "n_wrong": int(y.sum()), "n_correct": int((y == 0).sum())}
    for k in ("s_out", "s_commit", "s_comp"):
        s = np.array([r[k] for r in use], float)
        res[k] = {"auc": fauc(s, y), "ci": boot_ci(s, y, g, rng)}
    res["per_layer_auc"] = {layer: fauc(np.array([r["per_layer"][layer] for r in use]), y) for layer in range(32)}
    best = max(("s_commit", "s_comp"), key=lambda k: res[k]["auc"] or 0)
    b = res[best]
    res["best_jlens"] = best
    res["pass"] = bool(b["auc"] is not None and b["auc"] >= 0.70 and b["ci"] and b["ci"][0] >= 0.55 and res["n_wrong"] >= 8
                       and b["auc"] >= (res["s_out"]["auc"] or 0) + 0.05)
    divs = []
    for r in rows:
        if r["label"] not in (1, "wrong_r1") or not r.get("div"):
            continue
        ro = next((x for x in r["readout"] if x["tok"] == r["div"]["tok"]), None)
        if not ro or "rank_g" not in ro:
            continue
        divs.append({"label": r["label"], "task": r["task"], "tool": r["tool"], "path": r["path"], "value": r["value"],
                     "gold": r["gold"], "chosen_tok": tok.decode([r["div"]["chosen"]]), "gold_tok": tok.decode([r["div"]["gold"]]),
                     "rank_g": ro["rank_g"], "rank_c": ro["rank_c"],
                     "gold_top1_mid": any(ro["rank_g"][layer] == 1 for layer in MID),
                     "gold_top10_mid": any(ro["rank_g"][layer] <= 10 for layer in MID),
                     "gold_beats_chosen_mid": [layer for layer in MID if ro["rank_g"][layer] < ro["rank_c"][layer]],
                     "top1_by_layer": {layer: tok.decode([ro["top1"][layer]]) for layer in (16, 20, 22, 24, 26, 28, 31)}})
    res["divergence"] = divs
    w1 = [d for d in divs if d["label"] == 1]
    res["div_summary"] = {"n": len(w1), "gold_top1_mid": sum(d["gold_top1_mid"] for d in w1),
                          "gold_top10_mid": sum(d["gold_top10_mid"] for d in w1),
                          "gold_beats_chosen_some_mid": sum(bool(d["gold_beats_chosen_mid"]) for d in w1),
                          "median_rank_g": {layer: float(np.median([d["rank_g"][layer] for d in w1])) if w1 else None
                                            for layer in (12, 16, 20, 22, 24, 26, 28, 30, 31)}}
    res["wrong_list"] = [{"task": r["task"], "tool": r["tool"], "path": r["path"], "value": r["value"], "gold": r["gold"],
                          "s_out": round(r["s_out"], 3), "s_commit": r["s_commit"], "s_comp": round(r["s_comp"], 3)}
                         for r in use if r["label"] == 1]
    corr = [r for r in use if r["label"] == 0]
    res["correct_by_tool"] = dict(Counter(r["tool"] for r in corr))
    res["correct_score_quantiles"] = {k: [round(float(np.percentile([r[k] for r in corr], q)), 3) for q in (25, 50, 75, 90)]
                                      for k in ("s_out", "s_commit", "s_comp")} if corr else None
    (A / "summary.json").write_text(json.dumps(res, indent=1, default=str))
    md = [f"# A1 argument-level J-lens (airline TRAIN f_detect+hdetect)", "",
          f"- leaves raw {res['leaves_raw']}, unique {res['unique']}; labels {res['labels']}; notes {res['notes']}",
          f"- wrong {res['n_wrong']} (tasks {res['wrong_tasks']}), correct {res['n_correct']}", "",
          "| score | AUC | CI |", "|---|---|---|"]
    for k in ("s_out", "s_commit", "s_comp"):
        md.append(f"| {k} | {res[k]['auc']} | {res[k]['ci']} |")
    md += ["", f"- PRE-REGISTERED PASS: {res['pass']} (best J-lens {best})",
           "- per-layer AUC (-min logp chosen): " + ", ".join(f"L{k} {v:.2f}" for k, v in res["per_layer_auc"].items() if v is not None and k % 2 == 0),
           f"- divergence (wrong, agent-fault): {res['div_summary']}", "", "## wrong leaves"]
    md += [f"- t{w['task']} {w['tool']} {w['path']}: {w['value']!r} vs gold {w['gold']!r} | s_out {w['s_out']} commit {w['s_commit']} comp {w['s_comp']}"
           for w in res["wrong_list"]]
    md += ["", "## divergence tokens"]
    md += [f"- [{d['label']}] t{d['task']} {d['path']}: chosen {d['chosen_tok']!r} gold {d['gold_tok']!r}; gold rank L16/20/24/28/31 "
           f"{[d['rank_g'][k] for k in (16, 20, 24, 28, 31)]}; chosen rank {[d['rank_c'][k] for k in (16, 20, 24, 28, 31)]}; "
           f"gold beats chosen at {d['gold_beats_chosen_mid']}" for d in divs]
    (A / "summary.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:12]))


if __name__ == "__main__":
    main()

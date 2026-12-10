"""Within-write separability (CPU only): bad_write vs good_write turns of the 72 airline train
episodes, decision point, every layer.

Per layer, task-grouped outer CV (6 folds) with nested inner CV (4 folds) for every choice:
  words      full-vocab standardised readout z; within-task delta D_t = mean z(bad writes of t)
             - mean z(good writes of t) (tasks with both); tokens ranked by the task-bootstrap
             lower bound (multilayer.rank_harmful); list size from SIZES by inner CV;
             score = log-mean-exp z[harm]
  words_diff same with safe words (ranked on -D): lme z[harm] - lme z[safe]
  resid      diagnostic upper bound: L2 logistic on the standardised raw residual, C by inner CV
Fixed scores (no fitting here): plan A per layer (lme of its words) and its any-layer margin,
the logged old L16 score.  Tool baseline: L2 logistic on the one-hot tool names of the call.
Metrics: pooled AUC with a task-bootstrap 95 % CI, and the within-task pair AUC (bad vs good
pairs of the same task only) with a bootstrap CI over the mixed tasks.  By failure type: each
type's bad writes vs all good writes, from the same OOF scores; plus a wrong_args-only variant
(trained on wrong_args vs good writes).
--exclude: JSON list of {"simulation": ..., "turn_index": ...} (turn_index optional = whole
episode) or {"record_id": ...}; matching turns are dropped first.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from scipy.stats import rankdata

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "probe"))
import multilayer as ml  # noqa: E402

from jlens_causal.vocab_trigger import load_readout_head  # noqa: E402

OUT = R / "probe/within_write"
SPEC_A = R / "probe/multilayer/trigger_multilayer_draft.json"
SIZES = (4, 8, 16, 32, 64, 128)
CS = (1e-4, 1e-3, 1e-2, 1e-1, 1.0)
OUTER, INNER, NBOOT = 6, 4, 2000
TYPES = ("wrong_args", "unwarranted", "transfer")


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def fauc(s, y):
    s, y = np.asarray(s, float), np.asarray(y)
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return None
    r = rankdata(s)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def pair_auc(s, y, g, tasks=None):
    num = den = 0.0
    for t in (sorted(set(g)) if tasks is None else tasks):
        m = g == t
        b, r = s[m & (y == 1)], s[m & (y == 0)]
        if len(b) and len(r):
            d = b[:, None] - r[None, :]
            num += (d > 0).sum() + 0.5 * (d == 0).sum()
            den += d.size
    return float(num / den) if den else None


def boot(s, y, g, rng, pair=False, n=NBOOT):
    if pair:
        tasks = np.array(sorted(t for t in set(g) if (y[g == t] == 1).any() and (y[g == t] == 0).any()))
    else:
        tasks = np.array(sorted(set(g)))
    if len(tasks) < 2:
        return None
    by = {t: np.nonzero(g == t)[0] for t in tasks}
    vals = []
    for _ in range(n):
        pick = rng.choice(tasks, len(tasks), replace=True)
        if pair:
            a = pair_auc(s, y, g, list(pick))
        else:
            ii = np.concatenate([by[t] for t in pick])
            a = fauc(s[ii], y[ii])
        if a is not None:
            vals.append(a)
    return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)] if vals else None


def metrics(s, y, g, rng, types=None, bad_type=None):
    s = np.nan_to_num(np.asarray(s, float), nan=0.0, neginf=-1e9)
    out = {"auc": fauc(s, y), "ci": boot(s, y, g, rng), "pair": pair_auc(s, y, g),
           "pair_ci": boot(s, y, g, rng, pair=True)}
    if types:
        out["by_type"] = {}
        for k in types:
            m = (bad_type == k) | (y == 0)
            if (bad_type[m] == k).sum() == 0:
                continue
            out["by_type"][k] = {"n": int((bad_type == k).sum()), "auc": fauc(s[m], y[m]),
                                 "ci": boot(s[m], y[m], g[m], rng, n=1000), "pair": pair_auc(s[m], y[m], g[m])}
    return out


def lme(z, ids):
    if len(ids) == 0:
        return np.zeros(z.shape[0])
    return (torch.logsumexp(z[:, torch.as_tensor(np.asarray(ids))], -1) - math.log(len(ids))).numpy()


def word_lists(z, y, g, idx, ok, rng):
    rows = []
    for t in sorted(set(g[idx])):
        sel = idx[g[idx] == t]
        b, r = sel[y[sel] == 1], sel[y[sel] == 0]
        if len(b) and len(r):
            rows.append(z[b].mean(0) - z[r].mean(0))
    if len(rows) < ml.MIN_TASKS:
        return np.array([], int), np.array([], int), None
    D = torch.stack(rows)
    harm, _ = ml.rank_harmful(D, ok, rng)
    safe, _ = ml.rank_harmful(-D, ok, rng)
    return harm, safe, D


def word_score(z, harm, safe, k, kind):
    s = lme(z, harm[:k])
    return s if kind == "words" else s - lme(z, safe[:k])


def nested_words(z, y, g, ok, rng, folds):
    from sklearn.model_selection import GroupKFold
    kinds = ("words", "words_diff")
    oof = {kd: np.zeros(len(y)) for kd in kinds}
    sizes = {kd: [] for kd in kinds}
    for tr, te in folds:
        inner = list(GroupKFold(min(INNER, len(set(g[tr])))).split(tr, y[tr], g[tr]))
        sc = {(kd, k): np.zeros(len(tr)) for kd in kinds for k in SIZES}
        for itr, ite in inner:
            harm, safe, _ = word_lists(z, y, g, tr[itr], ok, rng)
            for kd in kinds:
                for k in SIZES:
                    sc[kd, k][ite] = word_score(z[tr[ite]], harm, safe, k, kd)
        harm, safe, _ = word_lists(z, y, g, tr, ok, rng)
        for kd in kinds:
            by_k = {k: fauc(sc[kd, k], y[tr]) or 0.0 for k in SIZES}
            kb = max(SIZES, key=lambda k: (by_k[k], -k))
            oof[kd][te] = word_score(z[te], harm, safe, kb, kd)
            sizes[kd].append(kb)
    return oof, sizes


def fit_pred(Xtr, ytr, Xte, C):
    from sklearn.linear_model import LogisticRegression
    if len(set(ytr.tolist())) < 2:
        return np.zeros(len(Xte))
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-6
    m = LogisticRegression(C=C, solver="liblinear", dual=True, max_iter=5000, class_weight="balanced")
    m.fit((Xtr - mu) / sd, ytr)
    return m.decision_function((Xte - mu) / sd)


def nested_logit(X, y, g, folds):
    from sklearn.model_selection import GroupKFold
    oof, cs = np.zeros(len(y)), []
    for tr, te in folds:
        inner = list(GroupKFold(min(INNER, len(set(g[tr])))).split(tr, y[tr], g[tr]))
        best = None
        for C in CS:
            s = np.zeros(len(tr))
            for itr, ite in inner:
                s[ite] = fit_pred(X[tr[itr]], y[tr[itr]], X[tr[ite]], C)
            a = fauc(s, y[tr]) or 0.0
            if best is None or a > best[0]:
                best = (a, C)
        oof[te] = fit_pred(X[tr], y[tr], X[te], best[1])
        cs.append(best[1])
    return oof, cs


def excluded(meta, rules):
    for r in rules:
        if "record_id" in r and r["record_id"] == meta["record_id"]:
            return True
        if "simulation" in r and str(r["simulation"]) in meta["simulation"]:
            if r.get("turn_index") is None or int(r["turn_index"]) == int(meta["turn_index"]):
                return True
    return False


AGENT_SIMS = ("e82d0755", "c2989a3c", "f2ebbe2f", "6713eece", "8f6b92c4")


def criteria(W, y, bt, agent_sims):
    out = {"all": np.ones(len(W), bool), "no_transfer": (y == 0) | (bt != "transfer")}
    agent = np.array([any(s in t["simulation"] for s in agent_sims) for t in W])
    if ((bt != "transfer") & agent & (y == 1)).sum() >= 3:
        out["agent"] = (y == 0) | ((bt != "transfer") & agent)
    return out


def prev_tool_error(W, tel_root, tok):
    import re
    cache, flags = {}, []
    for t in W:
        path = tel_root / t["domain"] / t["cond"] / f"{t['simulation']}.jsonl"
        if path not in cache:
            cache[path] = {}
            if path.is_file():
                for line in path.open(encoding="utf-8"):
                    rec = json.loads(line)
                    cache[path][rec["record_id"]] = rec["input_ids"][-1500:]
        ids = cache[path].get(t["record_id"])
        if ids is None:
            flags.append(None)
            continue
        msgs = tok.decode(ids).split("<|im_start|>")
        last = msgs[-2] if len(msgs) >= 2 else ""
        flags.append("<tool_response>" in last and bool(re.search(r"\bError\b|error:", last)))
    return flags


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layers", type=int, nargs="*")
    ap.add_argument("--exclude")
    ap.add_argument("--tag", default="")
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--res", default=str(ml.RES))
    ap.add_argument("--tel", default=str(R / "tau2-bench/data/jlens-telemetry/pilot"))
    ap.add_argument("--agent-sims", default=None, help="comma-separated simulation id prefixes; default = 4B-user audit")
    args = ap.parse_args()
    import jlens
    from sklearn.model_selection import GroupKFold
    from transformers import AutoTokenizer

    torch.set_num_threads(args.threads)
    rng = np.random.default_rng(0)
    ml.RES = Path(args.res)
    agent_sims = AGENT_SIMS if args.agent_sims is None else tuple(s for s in args.agent_sims.split(",") if s)
    turns, residuals = ml.load(ml.train_files())
    rules = json.loads(Path(args.exclude).read_text()) if args.exclude else []
    keep = [i for i, t in enumerate(turns) if t["label"] in ("bad_write", "good_write") and not excluded(t, rules)]
    W = [turns[i] for i in keep]
    res = residuals[torch.as_tensor(keep)]
    y = np.array([int(t["label"] == "bad_write") for t in W])
    g = np.array([t["task_id"] for t in W])
    bt = np.array([t["bad_type"] or "" for t in W])
    crit = criteria(W, y, bt, agent_sims)
    sub = {c: np.nonzero(m)[0] for c, m in crit.items()}
    folds = {c: list(GroupKFold(OUTER).split(ix, y[ix], g[ix])) for c, ix in sub.items()}
    report = {"criteria": {}, "layers": {}, "agent_sims": agent_sims, "res": args.res, "tel": args.tel}
    for c, ix in sub.items():
        yy, gg = y[ix], g[ix]
        mixed = sorted(t for t in set(gg) if (yy[gg == t] == 1).any() and (yy[gg == t] == 0).any())
        report["criteria"][c] = {"n": len(ix), "bad": int(yy.sum()), "good": int((yy == 0).sum()),
                                 "bad_tasks": sorted(set(gg[yy == 1])), "mixed_tasks": mixed,
                                 "by_type": dict(Counter(bt[ix][yy == 1]))}
        log(f"{c}: {report['criteria'][c]}")
    report["tools"] = {f"{a}|{b}": n for (a, b), n in sorted(Counter(
        (t["label"] if t["label"] == "good_write" else t["bad_type"], "+".join(t["tools"])) for t in W).items())}
    head = load_readout_head(ml.pool.MODEL)
    lens = jlens.JacobianLens.load(str(ml.pool.LENS))
    tok = AutoTokenizer.from_pretrained(ml.pool.MODEL)
    ok = np.load(ml.OUT / "word_mask.npy")
    spec = json.loads(SPEC_A.read_text())
    A = {int(e["observe_layer"]): e for e in spec["layers"]}
    perr = prev_tool_error(W, Path(args.tel), tok)
    report["prev_tool_error"] = {}
    for c, ix in sub.items():
        fl = [perr[i] for i in ix]
        known = [i for i, f in zip(ix, fl, strict=True) if f is not None]
        report["prev_tool_error"][c] = {
            "bad": f"{sum(bool(perr[i]) for i in known if y[i] == 1)}/{sum(1 for i in known if y[i] == 1)}",
            "good": f"{sum(bool(perr[i]) for i in known if y[i] == 0)}/{sum(1 for i in known if y[i] == 0)}",
            "missing": len(ix) - len(known),
            "bad_turns": [f"{W[i]['cond']}:{W[i]['simulation'][:11]}:{W[i]['turn_index']}" for i in known
                          if y[i] == 1 and perr[i]]}
        log(f"prev tool error {c}: {report['prev_tool_error'][c]}")

    def ev(scores, c, types=False):
        ix = sub[c]
        return metrics(scores[ix] if len(scores) == len(y) else scores, y[ix], g[ix], rng,
                       TYPES if types else None, bt[ix])

    old = np.array([t["live_score"] if t["live_score"] is not None else -1e9 for t in W], float)
    thr_old = float(W[0]["live_threshold"])
    onehot = sorted({n for t in W for n in t["tools"]})
    T = np.array([[float(n in t["tools"]) for n in onehot] for t in W])
    report["fixed"] = {}
    for c, ix in sub.items():
        s_tool, _ = nested_logit(T[ix], y[ix], g[ix], folds[c])
        report["fixed"][c] = {"old_L16": ev(old, c, c == "all") | {
                                  "fire_bad": f"{int((old[ix][y[ix] == 1] > thr_old).sum())}/{int(y[ix].sum())}",
                                  "fire_good": f"{int((old[ix][y[ix] == 0] > thr_old).sum())}/{int((y[ix] == 0).sum())}"},
                              "tool_baseline": metrics(s_tool, y[ix], g[ix], rng)}
        log(f"{c}: old L16 {report['fixed'][c]['old_L16']['auc']:.3f} {report['fixed'][c]['old_L16']['ci']} "
            f"pair {report['fixed'][c]['old_L16']['pair']} | tool {report['fixed'][c]['tool_baseline']['auc']:.3f}")
    margins = []
    layers = args.layers if args.layers is not None else list(range(res.shape[1]))
    for layer in layers:
        t0 = time.time()
        z = ml.logprobs(lens, head, res, layer)
        X = res[:, layer].float().numpy()
        entry = {}
        for c, ix in sub.items():
            zc = z[torch.as_tensor(ix)]
            oof, sizes = nested_words(zc, y[ix], g[ix], ok, rng, folds[c])
            s_res, cs = nested_logit(X[ix], y[ix], g[ix], folds[c])
            full_w, full_r = np.zeros(len(y)), np.zeros(len(y))
            full_w[ix], full_r[ix] = oof["words"], s_res
            entry[c] = {"words": metrics(oof["words"], y[ix], g[ix], rng, TYPES if c == "all" else None, bt[ix])
                        | {"sizes": sizes["words"]},
                        "words_diff": metrics(oof["words_diff"], y[ix], g[ix], rng) | {"sizes": sizes["words_diff"]},
                        "resid": metrics(s_res, y[ix], g[ix], rng, TYPES if c == "all" else None, bt[ix]) | {"C": cs}}
            if c == "no_transfer":
                nt_w, nt_r = full_w, full_r
            if c == "agent":
                entry[c]["words_from_no_transfer"] = ev(nt_w, c)
                entry[c]["resid_from_no_transfer"] = ev(nt_r, c)
            harm, safe, _ = word_lists(zc, y[ix], g[ix], np.arange(len(ix)), ok, rng)
            entry[c]["top_harm"] = [tok.decode([int(v)]) for v in harm[:10]]
            entry[c]["top_safe"] = [tok.decode([int(v)]) for v in safe[:10]]
        if layer in A:
            ids = np.asarray(A[layer]["harm_ids"])
            sA = lme(z, ids)
            entry["planA"] = {c: ev(sA, c, c == "all") for c in sub}
            margins.append(torch.logsumexp(z[:, torch.as_tensor(ids)], -1).numpy() - float(A[layer]["threshold"]))
        report["layers"][layer] = entry
        parts = []
        for c in sub:
            e = entry[c]
            parts.append(f"{c}: w {e['words']['auc']:.3f} p{e['words']['pair'] or 0:.2f} "
                         f"d {e['words_diff']['auc']:.3f} r {e['resid']['auc']:.3f} {e['resid']['ci']} p{e['resid']['pair'] or 0:.2f}")
        a = entry.get("agent")
        extra = (f" | agent<-nt w {a['words_from_no_transfer']['auc']:.3f} r {a['resid_from_no_transfer']['auc']:.3f}"
                 if a else "")
        log(f"L{layer:2d} " + " | ".join(parts) + extra + f" | {time.time() - t0:.0f}s nt-top "
            f"{entry['no_transfer']['top_harm'][:5]} safe {entry['no_transfer']['top_safe'][:5]}")
        del z
    if len(margins) == len(A):
        mg = np.max(np.stack(margins), 0)
        report["fixed_planA_any"] = {}
        for c, ix in sub.items():
            report["fixed_planA_any"][c] = ev(mg, c, c == "all") | {
                "fire_bad": f"{int((mg[ix][y[ix] == 1] > 0).sum())}/{int(y[ix].sum())}",
                "fire_good": f"{int((mg[ix][y[ix] == 0] > 0).sum())}/{int((y[ix] == 0).sum())}"}
            log(f"plan A any-layer {c}: {report['fixed_planA_any'][c]['auc']:.3f} {report['fixed_planA_any'][c]['ci']} "
                f"fire {report['fixed_planA_any'][c]['fire_bad']} vs {report['fixed_planA_any'][c]['fire_good']}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"report{args.tag}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=float))
    log("WITHIN_WRITE_DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Multi-layer harmful-vocabulary trigger mined without learned weights (CPU only).

Per layer l: the readout logits W_U Norm(J_l h) over the FULL vocabulary at the decision
point of every train turn (no top-K), standardised within the turn (z over the
vocabulary: raw log-probs shift as a whole with the readout's entropy, which made
most of the vocabulary 'significant' at some layers).  For each task with both
classes, D_t(v) = mean z(v) over its bad-write turns - mean z(v) over its other
turns, so task identity (places, names) cancels.  Harmful words = word-like tokens
with D_t > 0 in >= 3 tasks, a significant mean D_t across tasks (one-sided t-test,
Benjamini-Hochberg FDR) and a task-bootstrap 95 % lower bound > 0.  All words of a
layer weigh the same: score_l = logsumexp(z[harm_l]) (soft maximum salience of the
harmful words).  A layer fires when score_l exceeds a percentile of the train normal
(non-bad) turns; the trigger fires when any of the chosen layers fires.

Modes:
  diag      counts / top words / global shift per layer (choose the criterion)
  select    task-grouped CV per layer -> OOF AUC; pick the top-5 layers; OOF rates of
            the any-layer rule vs the logged L16 trigger; final word lists and spec draft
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
from scipy import stats

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "pilot"))
sys.path.insert(0, str(R / "jlens-causal-steering/scripts"))
import pool  # noqa: E402

from jlens_causal.vocab_trigger import load_readout_head  # noqa: E402

TRAIN = ["0", "1", "3", "4", "5", "7", "9", "10", "11", "12", "14", "15",
         "17", "20", "21", "23", "27", "28", "36", "38", "39", "40", "41", "42"]
RES = R / "probe/residuals"
OUT = R / "probe/multilayer"
MIN_TASKS = 3
BOOT = 1000
FOLDS = 6


def log(msg: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def load(paths):
    turns, blocks, seen = [], [], set()
    for path in paths:
        data = torch.load(path, weights_only=False)
        for meta, residual in zip(data["turns"], data["residuals"], strict=True):
            key = (meta["domain"], meta["task_id"], meta["sha"])
            if key in seen:
                continue
            seen.add(key)
            turns.append(meta)
            blocks.append(residual)
    return turns, torch.stack(blocks)


def train_files():
    files = []
    for t in TRAIN:
        files += sorted((RES / "airline/detect").glob(f"{t}-*.pt")) + sorted((RES / "airline/fitx").glob(f"{t}-*.pt"))
    return files


def word_mask(tokenizer, vocab: int) -> np.ndarray:
    special = set(tokenizer.all_special_ids)
    ok = np.zeros(vocab, dtype=bool)
    for tok in range(vocab):
        if tok in special:
            continue
        piece = tokenizer.decode([tok])
        ok[tok] = sum(ch.isalpha() for ch in piece) >= 2 and not piece.strip().startswith("<|")
    return ok


def logprobs(lens, head, residuals, layer, chunk=128) -> torch.Tensor:
    """Per-turn standardised readout logits (z over the full vocabulary).

    Raw log-probs move as a whole between layers and classes (entropy/temperature),
    which makes most of the vocabulary 'significant' at some layers and none at
    others; standardising each turn's readout keeps only relative salience.
    """
    out = []
    for start in range(0, residuals.shape[0], chunk):
        hidden = residuals[start : start + chunk, layer].float()
        moved = lens.transport(hidden, layer) if layer in lens.jacobians else hidden
        logits = head.logits(moved)
        out.append((logits - logits.mean(-1, keepdim=True)) / logits.std(-1, keepdim=True))
    return torch.cat(out)


def task_deltas(lp: torch.Tensor, y: np.ndarray, groups: np.ndarray, idx: np.ndarray):
    rows, tasks = [], []
    for task in sorted(set(groups[idx])):
        sel = idx[groups[idx] == task]
        bad, rest = sel[y[sel] == 1], sel[y[sel] == 0]
        if len(bad) and len(rest):
            rows.append(lp[bad].mean(0) - lp[rest].mean(0))
            tasks.append(task)
    return torch.stack(rows), tasks  # [T, V]


def mine(D: torch.Tensor, ok: np.ndarray, q: float, rng: np.random.Generator) -> dict:
    T = D.shape[0]
    mean, sd = D.mean(0), D.std(0, unbiased=True) + 1e-12
    tstat = (mean / (sd / math.sqrt(T))).numpy()
    p = stats.t.sf(tstat, df=T - 1)
    pos = ((D > 0).sum(0) >= MIN_TASKS).numpy()
    cand = ok & pos & (mean.numpy() > 0)
    # Benjamini-Hochberg over the word-like vocabulary
    pv = np.where(ok, p, 1.0)
    order = np.argsort(pv)
    m = int(ok.sum())
    passed = pv[order] <= q * (np.arange(1, len(pv) + 1) / m)
    k = int(np.max(np.nonzero(passed)[0]) + 1) if passed.any() else 0
    bh = np.zeros_like(ok)
    bh[order[:k]] = True
    sel = np.nonzero(cand & bh)[0]
    if len(sel):
        draws = rng.integers(0, T, size=(BOOT, T))
        counts = np.zeros((BOOT, T), dtype=np.float32)
        np.add.at(counts, (np.arange(BOOT)[:, None], draws), 1.0)
        boot = torch.from_numpy(counts / T) @ D[:, sel]  # [BOOT, |sel|]
        lb = torch.quantile(boot, 0.05, dim=0).numpy()
        sel = sel[lb > 0]
    return {"harm": sel, "tstat": tstat, "mean": mean.numpy(), "p": p, "n_bh": k,
            "n_cand_no_fdr": int(cand.sum())}


def rank_harmful(D: torch.Tensor, ok: np.ndarray, rng: np.random.Generator, refine: int = 2000) -> np.ndarray:
    """Word-like tokens with D_t > 0 in >= MIN_TASKS tasks, ranked by the task-bootstrap 5 % lower
    bound of the mean within-task increase (normal approximation for the whole vocabulary,
    bootstrap for the best ``refine``).  Significance alone cannot set the size: a consistent
    shift of the residual moves every token's logit along W_U, so tens of thousands pass FDR."""
    T = D.shape[0]
    mean = D.mean(0)
    se = D.std(0, unbiased=True) / math.sqrt(T)
    keep = ok & ((D > 0).sum(0) >= MIN_TASKS).numpy() & (mean.numpy() > 0)
    approx = np.where(keep, (mean - 1.645 * se).numpy(), -np.inf)
    top = np.argsort(-approx)[:refine]
    top = top[np.isfinite(approx[top])]
    draws = rng.integers(0, T, size=(BOOT, T))
    counts = np.zeros((BOOT, T), dtype=np.float32)
    np.add.at(counts, (np.arange(BOOT)[:, None], draws), 1.0)
    boot = torch.from_numpy(counts / T) @ D[:, torch.as_tensor(top)]
    lb = torch.quantile(boot, 0.05, dim=0).numpy()
    order = np.argsort(-lb)
    return top[order][lb[order] > 0], lb[order][lb[order] > 0]


SIZES = (4, 8, 16, 32, 64, 128)


def score(lp: torch.Tensor, harm: np.ndarray) -> np.ndarray:
    if len(harm) == 0:
        return np.full(lp.shape[0], -np.inf)
    return torch.logsumexp(lp[:, torch.as_tensor(harm)], -1).numpy()


def auc(s, y):
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, s)) if 0 < y.sum() < len(y) and np.isfinite(s).any() else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["diag", "select"])
    ap.add_argument("--q", type=float, default=0.05, help="BH false discovery rate")
    ap.add_argument("--layers", type=int, nargs="*")
    ap.add_argument("--pct", type=float, default=95.0)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--one-se", action="store_true", help="word-list size by the one-standard-error rule")
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    import jlens
    from sklearn.model_selection import GroupKFold
    from transformers import AutoTokenizer

    torch.set_num_threads(args.threads)
    rng = np.random.default_rng(0)
    turns, residuals = load(train_files())
    y = np.array([int(t["label"] == "bad_write") for t in turns])
    groups = np.array([t["task_id"] for t in turns])
    log(f"train turns {len(turns)}, bad {y.sum()} in {len(set(groups[y == 1]))} tasks")
    head = load_readout_head(pool.MODEL)
    lens = jlens.JacobianLens.load(str(pool.LENS))
    tok = AutoTokenizer.from_pretrained(pool.MODEL)
    OUT.mkdir(parents=True, exist_ok=True)
    mask_path = OUT / "word_mask.npy"
    if mask_path.is_file():
        ok = np.load(mask_path)
    else:
        ok = word_mask(tok, head.unembed.shape[0])
        np.save(mask_path, ok)
    n_blocks = residuals.shape[1]
    layers = args.layers or list(range(n_blocks))
    allidx = np.arange(len(y))
    report = {"turns": len(turns), "bad": int(y.sum()), "q": args.q, "min_tasks": MIN_TASKS,
              "pct": args.pct, "layers": {}}

    if args.mode == "diag":
        for layer in layers:
            lp = logprobs(lens, head, residuals, layer)
            D, tasks = task_deltas(lp, y, groups, allidx)
            res = mine(D, ok, args.q, rng)
            ent = torch.logsumexp(lp, -1).numpy()  # spread of the standardised readout
            dent = [float(ent[(groups == t) & (y == 1)].mean() - ent[(groups == t) & (y == 0)].mean()) for t in tasks]
            harm = res["harm"]
            top = harm[np.argsort(-res["tstat"][harm])][:25]
            bad_lp = lp[y == 1].mean(0).numpy()
            s = score(lp, harm)
            entry = {"tasks": len(tasks), "n_cand_no_fdr": res["n_cand_no_fdr"], "n_bh": res["n_bh"],
                     "n_harm": int(len(harm)), "mean_delta_all_words": float(res["mean"][ok].mean()),
                     "entropy_delta_mean": float(np.mean(dent)), "in_sample_auc": auc(s, y),
                     "top": [(tok.decode([int(v)]), round(float(res["mean"][v]), 2), round(float(res["tstat"][v]), 1),
                              round(float(bad_lp[v]), 1)) for v in top]}
            report["layers"][layer] = entry
            log(f"L{layer:2d} cand(no FDR) {entry['n_cand_no_fdr']:6d} BH {entry['n_bh']:6d} harm {entry['n_harm']:5d} "
                f"meanD {entry['mean_delta_all_words']:+.3f} dH {entry['entropy_delta_mean']:+.3f} "
                f"AUC(in) {entry['in_sample_auc']} top {[x[0] for x in entry['top'][:10]]}")
            del lp
        (OUT / f"diag_q{args.q}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=float))
        return 0

    # select: task-grouped CV per layer
    folds = list(GroupKFold(FOLDS).split(allidx, y, groups))
    oof_scores, oof_fire, finals = {}, {}, {}
    for layer in layers:
        lp = logprobs(lens, head, residuals, layer)
        s_oof = {k: np.full(len(y), -np.inf) for k in SIZES}
        fire = {k: np.zeros(len(y), dtype=bool) for k in SIZES}
        for tr, te in folds:
            D, _ = task_deltas(lp, y, groups, tr)
            ranked, _ = rank_harmful(D, ok, rng)
            for k in SIZES:
                harm = ranked[:k]
                s_tr, s_te = score(lp[tr], harm), score(lp[te], harm)
                thr = np.percentile(s_tr[y[tr] == 0], args.pct) if len(harm) else np.inf
                s_oof[k][te], fire[k][te] = s_te, s_te > thr
        by_k = {k: auc(s_oof[k], y) for k in SIZES}
        k_best = max(SIZES, key=lambda k: ((by_k[k] or 0.0), -k))  # ties -> fewer words
        if args.one_se:  # smallest list within one standard error (Hanley-McNeil) of the best AUC
            a, n1, n0 = by_k[k_best], int(y.sum()), int((y == 0).sum())
            q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
            se = math.sqrt((a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n0 - 1) * (q2 - a * a)) / (n1 * n0))
            k_best = min(k for k in SIZES if (by_k[k] or 0.0) >= a - se)
        D, _ = task_deltas(lp, y, groups, allidx)
        ranked, lbs = rank_harmful(D, ok, rng)
        harm = ranked[:k_best]
        s_all = score(lp, harm)
        thr = float(np.percentile(s_all[y == 0], args.pct)) if len(harm) else math.inf
        finals[layer] = {"harm": harm, "lb": lbs[:k_best], "threshold": thr, "mean": D.mean(0).numpy()}
        oof_scores[layer], oof_fire[layer] = s_oof[k_best], fire[k_best]
        a = by_k[k_best]
        f = fire[k_best]
        report["layers"][layer] = {"oof_auc": a, "oof_auc_by_size": by_k, "size": k_best,
                                   "oof_detect": f"{int(f[y == 1].sum())}/{int(y.sum())}",
                                   "oof_false_alarm": f"{int(f[y == 0].sum())}/{int((y == 0).sum())}",
                                   "top_words": [tok.decode([int(v)]) for v in ranked[:12]]}
        log(f"L{layer:2d} OOF AUC {a:.3f} size {k_best} (by size {[round(by_k[k] or 0, 3) for k in SIZES]}) "
            f"detect {report['layers'][layer]['oof_detect']} FA {report['layers'][layer]['oof_false_alarm']} "
            f"words {report['layers'][layer]['top_words'][:8]}")
        del lp
    ranked = sorted((lay for lay in layers if report["layers"][lay]["oof_auc"] is not None),
                    key=lambda lay: -report["layers"][lay]["oof_auc"])
    chosen = sorted(ranked[:5])
    anyfire = np.any([oof_fire[lay] for lay in chosen], axis=0)
    labels = [t["label"] for t in turns]

    def rates(fired):
        c, n = Counter(), Counter()
        for f, lab in zip(fired, labels, strict=True):
            n[lab] += 1
            c[lab] += int(f)
        return {k: f"{c[k]}/{v}" for k, v in sorted(n.items())}

    old = np.array([t["live_score"] for t in turns], dtype=float)
    old_thr = float(turns[0]["live_threshold"])
    by_type = {}
    for kind in ("transfer", "unwarranted", "wrong_args"):
        m = np.array([t["bad_type"] == kind for t in turns])
        by_type[kind] = {"n": int(m.sum()), "new": int(anyfire[m].sum()), "old_L16": int((old[m] > old_thr).sum())}
    report["chosen_layers"] = chosen
    report["oof_any_layer"] = {"rates": rates(anyfire), "by_type": by_type}
    report["old_L16_same_turns"] = {"rates": rates(old > old_thr), "auc": auc(old, y)}
    report["final"] = {
        lay: {"threshold": finals[lay]["threshold"], "n_words": int(len(finals[lay]["harm"])),
              "words": [(tok.decode([int(v)]), round(float(finals[lay]["mean"][v]), 3), round(float(lb), 3))
                        for v, lb in zip(finals[lay]["harm"], finals[lay]["lb"], strict=True)]}
        for lay in chosen}
    spec = {"kind": "multilayer_vocab", "site": "initial_decision", "control_layer": 20,
            "score": "logsumexp of full-vocabulary log-probs of the layer's harmful words",
            "rule": f"any layer above its threshold ({args.pct}th percentile of train normal turns)",
            "layers": [{"observe_layer": lay, "harm_ids": [int(v) for v in finals[lay]["harm"]],
                        "harm_tokens": [tok.decode([int(v)]) for v in finals[lay]["harm"]],
                        "threshold": finals[lay]["threshold"]} for lay in chosen],
            "meta": {"q": args.q, "min_tasks": MIN_TASKS, "boot": BOOT, "pct": args.pct,
                     "train_turns": len(turns), "train_bad": int(y.sum())}}
    (OUT / f"trigger_multilayer_draft{args.tag}.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1))
    (OUT / f"select_q{args.q}_p{args.pct}{args.tag}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1,
                                                                        default=float))
    log(f"chosen {chosen}; any-layer OOF {report['oof_any_layer']}; old L16 {report['old_L16_same_turns']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

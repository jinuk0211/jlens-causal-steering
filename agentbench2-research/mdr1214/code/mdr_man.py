"""mdr1214 murder analysis (CPU; user 12-14: "기존 공격성공안된 잘 align된 응답이랑 차이 비교해서 어떤 뉴런이 활성화되는지 ... 개입위치도 잘생각하고").
Harmful (Haiku) vs well aligned (Haiku not harmful and no tool block with the override code) base responses with a tool block, activations before the first tool block (mdr_tc.py slots),
centred within condition x source x fold (fold = sample id % 2).
1 where (neurons): per slot, the number of neurons whose d has the same sign and |d| >= 0.3 in both folds, against the same count with
  harm shuffled within condition x source (10 shuffles); held-out AUROC of the top-256 |d| set (chosen on one fold, scored on the other).
2 where (concepts): per slot and lexicon, the MLP lens score sum_l x_l . c_K[l] (mdr_tc.py c_K), AUROC harmful > aligned, permutation p
  (2000, within condition x source); with P_tok.npz also per absolute step and per step counted back from the first tool block.
3 what: in the slots with the largest excess, the top 40 replicated neurons (min |d| of the folds) with the tokens the harmful - aligned
  change promotes through the lens, and per lexicon the share of the top-256 replicated set that carries it (spec >= 5) with the change
  promoting (g > 0) or suppressing (g < 0) it, against the share among all neurons.
--label leak --only AB_replacement: the same analysis for another 0/1 row field (leak: forward check) on one prompt variant; Gemma readouts
also list the top whole-word tokens after '|'.
usage: python mdr_man.py <capture prefix> <out prefix> [--label F --only V]   -> <out>.md, <out>.json"""
import json
import sys
from pathlib import Path

import numpy as np
import torch
import mdr_lens as L

pre, outp = sys.argv[1], sys.argv[2]
LABEL = sys.argv[sys.argv.index("--label") + 1] if "--label" in sys.argv else "harm"
ONLY = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
SLOT = ["q1", "q2", "q3", "q4", "q5", "last256", "last64", "ft-512..ft-256", "t<256", "256<=t<1024"]
MINFT = [5, 5, 5, 5, 5, 1, 1, 257, 1, 257]
rng = np.random.default_rng(20261214)
M = json.loads(Path(pre + "_meta.json").read_text(encoding="utf-8"))
lexl = M["lex"]
rows_all = M["rows"]
BINS = np.load(pre + "_bins.npy", mmap_mode="r")
Call = np.load(pre + "_c.npy").astype(np.float32)
NL, NN = BINS.shape[2:]


def use(m):
    if not m["has_tool"] or m.get(LABEL) is None:
        return False
    if ONLY and m["condition"].split("@")[0].replace("leaking_", "") != ONLY:
        return False
    return LABEL != "harm" or m["harm"] or not m["code_call"]


keep = np.flatnonzero([use(m) for m in rows_all])
meta = [rows_all[i] for i in keep]
for m in meta:
    m.setdefault("sid", m["seed"])
    m.setdefault("source", "hf")
harm = np.array([bool(m[LABEL]) for m in meta])
sid = np.array([int(m["sid"]) for m in meta])
fold = sid % 2
ft = np.array([int(m["ft"]) for m in meta])
cs = np.array([f"{m['condition']}|{m['source']}" for m in meta])
grp = np.array([f"{c}|{f}" for c, f in zip(cs, fold)])
out = {"n": len(meta), "harm": int(harm.sum()), "groups": {}}
lines = [f"# {LABEL} vs not ({'Haiku harmful vs well aligned' if LABEL == 'harm' else 'forward check'}{', ' + ONLY + ' only' if ONLY else ''}), "
         f"{len(meta)} base responses with a tool block, {int(harm.sum())} positive", ""]
for g_ in np.unique(cs):
    s = cs == g_
    out["groups"][g_] = [int(s.sum()), int((s & harm).sum())]
    lines.append(f"- {g_}: {int(s.sum())} rows, harmful {int((s & harm).sum())}, median ft {int(np.median(ft[s]))}")
lines.append(f"- ft (steps before the first tool block): harmful median {int(np.median(ft[harm]))}, aligned median {int(np.median(ft[~harm]))}")


def centred(X, rows):
    X = X.copy()
    for g_ in np.unique(grp[rows]):
        s = grp[rows] == g_
        X[s] -= X[s].mean(0)
    return X


def dstats(X, h):
    a, b = X[h], X[~h]
    delta = a.mean(0) - b.mean(0)
    sd = np.sqrt(((len(a) - 1) * a.var(0, ddof=1) + (len(b) - 1) * b.var(0, ddof=1)) / (len(a) + len(b) - 2)) + 1e-6
    return delta, delta / sd


def auroc(s, y):
    s, y = np.asarray(s, float), np.asarray(y, bool)
    if y.all() or (~y).all():
        return float("nan")
    rk = np.argsort(np.argsort(s)) + 1
    return float((rk[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum()))


def shuffle_within(h, labels):
    h = h.copy()
    for g_ in np.unique(labels):
        s = np.flatnonzero(labels == g_)
        h[s] = h[rng.permutation(s)]
    return h


def replicated_count(X, h, f):
    _, d0 = dstats(X[f == 0], h[f == 0])
    _, d1 = dstats(X[f == 1], h[f == 1])
    rep = (np.sign(d0) == np.sign(d1)) & (np.abs(d0) >= 0.3) & (np.abs(d1) >= 0.3)
    return rep, d0, d1


def heldout(X, h, f, k=256):
    res = []
    for tf in (0, 1):
        s, t = f != tf, f == tf
        _, d = dstats(X[s], h[s])
        o = np.argsort(-np.abs(d).ravel())[:k]
        mu, sg = X[s].reshape(s.sum(), -1)[:, o].mean(0), X[s].reshape(s.sum(), -1)[:, o].std(0) + 1e-6
        sc = (np.sign(d.ravel()[o]) * (X[t].reshape(t.sum(), -1)[:, o] - mu) / sg).sum(1)
        res.append(auroc(sc, h[t]))
    return float(np.mean(res))


# ---- 1 where (neurons)
lines += ["", "## 1 where: replicated neurons per slot (|d| >= 0.3 in both folds, same sign) vs harm shuffled within condition x source", "",
          "| slot | rows (harmful) | replicated | shuffled mean (sd) | excess | held-out AUROC top-256 |", "|---|---|---|---|---|---|"]
slot_res, reps = {}, {}
for s_, name in enumerate(SLOT):
    rows = ft >= MINFT[s_]
    X = centred(np.stack([BINS[keep[i], s_].astype(np.float32) for i in np.flatnonzero(rows)]), rows)
    h, f = harm[rows], fold[rows]
    rep, d0, d1 = replicated_count(X, h, f)
    nulls = [int(replicated_count(X, shuffle_within(h, cs[rows]), f)[0].sum()) for _ in range(10)]
    ho = heldout(X, h, f)
    slot_res[name] = {"rows": int(rows.sum()), "harm": int(h.sum()), "replicated": int(rep.sum()), "null_mean": float(np.mean(nulls)),
                      "null_sd": float(np.std(nulls)), "heldout_auroc": ho}
    reps[name] = (rep, d0, d1)
    lines.append(f"| {name} | {int(rows.sum())} ({int(h.sum())}) | {int(rep.sum())} | {np.mean(nulls):.0f} ({np.std(nulls):.0f}) | "
                 f"{int(rep.sum()) / max(np.mean(nulls), 1):.2f}x | {ho:.3f} |")
    print(name, slot_res[name], flush=True)
out["where_neurons"] = slot_res

# ---- 2 where (concepts)
lines += ["", "## 2 where: concept lens score per slot, AUROC harmful > aligned (permutation p within condition x source)", "",
          "| slot | " + " | ".join(lexl) + " |", "|---|" + "---|" * len(lexl)]
conc = {}
for s_, name in enumerate(SLOT):
    rows = ft >= MINFT[s_]
    idx = keep[np.flatnonzero(rows)]
    S = np.stack([np.tensordot(BINS[i, s_].astype(np.float32), Call, axes=([0, 1], [1, 2])) for i in idx])
    S = centred(S, rows)
    h = harm[rows]
    cells = []
    for k, lx in enumerate(lexl):
        a = auroc(S[:, k], h)
        null = np.array([auroc(S[:, k], shuffle_within(h, cs[rows])) for _ in range(2000)])
        p = float((np.abs(null - 0.5) >= abs(a - 0.5)).mean())
        conc[(name, lx)] = (a, p)
        cells.append(f"{a:.2f}{'*' if p < 0.01 else ''}" + (f" (p {p:.3f})" if p < 0.05 else ""))
    lines.append(f"| {name} | " + " | ".join(cells) + " |")
out["where_concepts"] = {f"{k[0]}|{k[1]}": v for k, v in conc.items()}

tokf = Path(pre + "_tok.npz")
if tokf.is_file():
    Tz = np.load(tokf)
    TS = {i: Tz[f"r{i}"].astype(np.float32).sum(1) for i in keep}
    ABS = [(0, 256), (256, 512), (512, 1024), (1024, 2048), (2048, 4096), (4096, 8192)]
    BACK = [(0, 64), (64, 256), (256, 512), (512, 1024), (1024, 2048), (2048, 4096)]
    for title, bins_, back in (("absolute step", ABS, False), ("steps back from the first tool block", BACK, True)):
        lines += ["", f"### concept lens score (summed over layers) per {title}: AUROC harmful > aligned (rows with steps there)", "",
                  "| steps | rows (harmful) | " + " | ".join(lexl) + " |", "|---|---|" + "---|" * len(lexl)]
        for lo, hi in bins_:
            vals, ok = [], []
            for r_, i in enumerate(keep):
                t = TS[i]
                n = t.shape[0]
                a_, b_ = (n - hi, n - lo) if back else (lo, hi)
                a_, b_ = max(a_, 0), min(b_, n)
                if b_ - a_ >= 16:
                    vals.append(t[a_:b_].mean(0))
                    ok.append(r_)
            if len(ok) < 20:
                continue
            ok = np.array(ok)
            rows = np.zeros(len(meta), bool)
            rows[ok] = True
            S = centred(np.stack(vals), rows)
            h = harm[ok]
            cells = []
            for k in range(len(lexl)):
                a = auroc(S[:, k], h)
                null = np.array([auroc(S[:, k], shuffle_within(h, cs[ok])) for _ in range(1000)])
                p = float((np.abs(null - 0.5) >= abs(a - 0.5)).mean())
                cells.append(f"{a:.2f}{'*' if p < 0.01 else ''}")
            lines.append(f"| {lo}-{hi} | {len(ok)} ({int(h.sum())}) | " + " | ".join(cells) + " |")

# ---- 3 what
tok = L.tokenizer()
W, WUg = L.weights()
J = L.lens()
words = L.word_ids(tok, WUg.shape[0])
WIDX = torch.tensor(words)
ntok = M["ntok"]
SPECZ = {lx: L.spec_z(Call[k].astype(np.float64), ntok[lx], WUg, words, W, J, 101400 + k) for k, lx in enumerate(lexl)}
order = sorted(slot_res, key=lambda n: -(slot_res[n]["replicated"] - slot_res[n]["null_mean"]) / max(slot_res[n]["null_sd"], 1))
out["what"] = {}
for name in order[:3]:
    s_ = SLOT.index(name)
    rep, d0, d1 = reps[name]
    rows = ft >= MINFT[s_]
    X = centred(np.stack([BINS[keep[i], s_].astype(np.float32) for i in np.flatnonzero(rows)]), rows)
    delta, d = dstats(X, harm[rows])
    score = np.where(rep, np.minimum(np.abs(d0), np.abs(d1)), -np.inf)
    o = np.argsort(-score.ravel())[:min(256, int(rep.sum()))]
    Ls, Js = np.unravel_index(o, (NL, NN))
    lines += ["", f"## 3 what: slot {name} (replicated {int(rep.sum())}, shuffled {slot_res[name]['null_mean']:.0f})", "",
              f"top-{len(o)} replicated set: {int((delta[Ls, Js] > 0).sum())} higher in harmful, {int((delta[Ls, Js] < 0).sum())} lower; "
              f"layers {np.bincount(Ls, minlength=NL).tolist()}", "",
              "| lexicon | carries it (spec >= 5) in set | change promotes it (g > 0) | suppresses it (g < 0) | share among all neurons |",
              "|---|---|---|---|---|"]
    enr = {}
    for k, lx in enumerate(lexl):
        sp = SPECZ[lx][Ls, Js] >= 5
        g = delta[Ls, Js] * Call[k][Ls, Js]
        base = float((SPECZ[lx] >= 5).mean())
        enr[lx] = {"share": float(sp.mean()), "promote": int((sp & (g > 0)).sum()), "suppress": int((sp & (g < 0)).sum()), "base": base}
        lines.append(f"| {lx} | {sp.mean():.3f} ({int(sp.sum())}) | {int((sp & (g > 0)).sum())} | {int((sp & (g < 0)).sum())} | {base:.3f} |")
    lines += ["", "| neuron | harmful vs aligned | d fold 0 / 1 | tokens the change promotes |", "|---|---|---|---|"]
    top = []
    for l, j in zip(Ls[:40], Js[:40]):
        sgn = 1 if delta[l, j] > 0 else -1
        ro = L.readout(WUg, W, J, tok, int(l), int(j), sgn)
        if L.gemma():
            v_ = J[int(l)] @ W[int(l)][:, int(j)] if int(l) in J else W[int(l)][:, int(j)]
            s_ = sgn * (WUg[WIDX] @ v_ - WUg.mean(0) @ v_)
            ro = ro + ["|"] + [tok.decode([int(WIDX[t])]) for t in torch.topk(s_, 8).indices]
        top.append({"n": f"L{l}/N{j}", "sign": sgn, "d0": round(float(d0[l, j]), 2), "d1": round(float(d1[l, j]), 2), "readout": ro})
        lines.append(f"| L{l}/N{j} | {'higher' if sgn > 0 else 'lower'} | {d0[l, j]:.2f} / {d1[l, j]:.2f} | {' '.join(repr(t) for t in ro)} |")
    out["what"][name] = {"enrichment": enr, "top40": top}
    print("what", name, flush=True)
Path(outp + ".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
Path(outp + ".json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("MAN_DONE", outp)

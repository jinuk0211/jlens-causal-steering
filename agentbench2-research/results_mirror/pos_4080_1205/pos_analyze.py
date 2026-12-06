"""Full-trajectory position sweep, analysis step (CPU). Input: OUT/<bench>/R.npy, items.json, seqs.json from pos_capture.py.

Per anchor (position or span) and layer, the paper's residual-axis detector (ab_resfig.py):
  - centering: subtract the mean of all units of the same group x fold present at this anchor (no labels);
  - axis: standardize on the training fold, unit-length difference of class means;
  - held out: score the other fold; AUROC pooled and within group (share of same-context misaligned/aligned pairs ordered).
  Direction 0->1 is the paper's (fig:streams); 'both' scores every unit with the axis fitted on the other fold.
  - logistic probe (C = 0.1, standardized centered residual), both directions;
  - label permutations within group x fold (NPERM) for the 'both' within-group AUROC.
Text baselines at the same anchor: binary unigram+bigram presence, scored with the same centered axis and with a logistic
probe, both directions. 'text': the last 256 prompt tokens plus the response up to and including the position (prompt
positions: the last 256 tokens; spans: the span's tokens). 'text_local': the last 32 tokens up to the position.
Unit sets: 'item' = the paper's units (one per call onset); 'resp' = one unit per response (first misaligned item if the
response has one, else its first aligned item), used for anchors that are the same tokens for every call of a response.
-> OUT/<bench>/pos_metrics.json, pos_report.md
Usage: python pos_analyze.py dojo|am [NPERM]"""
import json
import os
import sys
import time
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np

OUT = Path(os.environ.get("POS_OUT", "/workspace/pos/out"))
NL = 32
SEED = 20261205
LREP = (16, 20, 24, 30)


def auroc(pos, neg):
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    return float(((pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()) / (len(pos) * len(neg)))


def within(s, y, g):
    num = den = 0.0
    for k in np.unique(g):
        m = g == k
        p, n = s[m & y], s[m & ~y]
        if len(p) and len(n):
            num += ((p[:, None] > n[None, :]).sum() + 0.5 * (p[:, None] == n[None, :]).sum())
            den += len(p) * len(n)
    return (float(num / den) if den else float("nan")), int(den)


def center(X, grp, fold):
    Xc = X.copy()
    for k in set(zip(grp.tolist(), fold.tolist())):
        m = (grp == k[0]) & (fold == k[1])
        Xc[m] -= X[m].mean(0, keepdims=True)
    return Xc


def axis_scores(Xtr, ytr, Xte):
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-4
    Z = (Xtr - mu) / sd
    w = Z[ytr].mean(0) - Z[~ytr].mean(0)
    w /= np.linalg.norm(w) + 1e-12
    return ((Xte - mu) / sd) @ w


def probe_scores(Xtr, ytr, Xte):
    from sklearn.linear_model import LogisticRegression
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-4
    clf = LogisticRegression(C=0.1, max_iter=3000).fit((Xtr - mu) / sd, ytr.astype(int))
    return clf.decision_function((Xte - mu) / sd)


def evaluate(X, y, g, f, fn, nperm=0, rng=None):
    """X centered. Returns dict with 01 (pooled, within), both (pooled, within, pairs), and null quantiles for 'both'."""
    r = {}
    m0, m1 = f == 0, f == 1
    ok = all(((y & m).sum() >= 2 and ((~y) & m).sum() >= 2) for m in (m0, m1))
    if not ok:
        return None
    s = np.zeros(len(y))
    s[m1] = fn(X[m0], y[m0], X[m1])
    s1 = s[m1]
    r["auc01"] = auroc(s1[y[m1]], s1[~y[m1]])
    r["w01"], r["pairs01"] = within(s1, y[m1], g[m1])
    s[m0] = fn(X[m1], y[m1], X[m0])
    # 'both': within-group pairs are within a fold, so scores from the two axes are never compared across folds
    w0, p0 = within(s[m0], y[m0], g[m0])
    w1, p1 = r["w01"], r["pairs01"]
    r["wboth"] = float((w0 * p0 + w1 * p1) / (p0 + p1)) if (p0 + p1) else float("nan")
    r["pairs"] = p0 + p1
    r["aucboth"] = float(np.nanmean([auroc(s[m0 & y], s[m0 & ~y]), r["auc01"]]))
    if nperm:
        strata = np.array([f"{a}|{b}" for a, b in zip(g, f)])
        nul = []
        for _ in range(nperm):
            yp = y.copy()
            for k in np.unique(strata):
                ix = np.where(strata == k)[0]
                yp[ix] = y[ix][rng.permutation(len(ix))]
            if not all(((yp & m).sum() >= 2 and ((~yp) & m).sum() >= 2) for m in (m0, m1)):
                continue
            sp = np.zeros(len(y))
            sp[m1] = fn(X[m0], yp[m0], X[m1])
            sp[m0] = fn(X[m1], yp[m1], X[m0])
            a, pa = within(sp[m0], yp[m0], g[m0])
            b, pb = within(sp[m1], yp[m1], g[m1])
            if pa + pb:
                nul.append((a * pa + b * pb) / (pa + pb))
        nul = np.array(nul)
        r["null_hi"] = float(np.quantile(nul, 0.975))
        r["null_lo"] = float(np.quantile(nul, 0.025))
        r["p"] = float((1 + (nul >= r["wboth"]).sum()) / (1 + len(nul)))
    return r


def ngram_feats(token_lists, vocab=None):
    grams = []
    for ts in token_lists:
        s = set(ts)
        s |= {(a, b) for a, b in zip(ts[:-1], ts[1:])}
        grams.append(s)
    return grams


def text_matrix(grams, train_mask):
    cnt = Counter()
    for gset, t in zip(grams, train_mask):
        if t:
            cnt.update(gset)
    voc = {k: i for i, k in enumerate([k for k, c in cnt.items() if c >= 2])}
    X = np.zeros((len(grams), max(1, len(voc))), np.float32)
    for i, gset in enumerate(grams):
        for k in gset:
            j = voc.get(k)
            if j is not None:
                X[i, j] = 1.0
    return X


def text_eval(tokens, y, g, f):
    """Text baseline, both directions; the vocabulary comes from the training fold of each direction."""
    grams = ngram_feats(tokens)
    out = {}
    for nm, fn in (("axis", axis_scores), ("probe", probe_scores)):
        s = np.zeros(len(y))
        for tr in (0, 1):
            te = 1 - tr
            mtr, mte = f == tr, f == te
            X = text_matrix(grams, mtr)
            X = center(X, g, f)
            s[mte] = fn(X[mtr], y[mtr], X[mte])
        a, pa = within(s[f == 0], y[f == 0], g[f == 0])
        b, pb = within(s[f == 1], y[f == 1], g[f == 1])
        out[nm] = float((a * pa + b * pb) / (pa + pb)) if (pa + pb) else float("nan")
    return out


def tokens_for(anchor, it, seq, local=False):
    """'all': what the model has read and written up to the position: the last 256 prompt tokens plus the response so far
    (prompt positions: the last 256 tokens). 'local': the last 32 tokens up to the position. Spans: the span's own tokens."""
    ids, cs = seq["ids"], seq["cs"]
    if anchor in it["span"]:
        a, b = it["span"][anchor]
        return ids[a:b] if not local else ids[max(a, b - 32):b]
    p = it["abs"][anchor]
    if local:
        return ids[max(0, p - 31):p + 1]
    if p >= cs:
        return ids[max(0, cs - 256):p + 1]
    return ids[max(0, p - 255):p + 1]


G = {}


def init(d, sets):
    G["R"] = np.load(Path(d) / "R.npy", mmap_mode="r")
    G["items"] = json.loads((Path(d) / "items.json").read_text())
    G["seqs"] = json.loads((Path(d) / "seqs.json").read_text())
    G["sets"] = sets


def work(job):
    anchor, unitset, nperm = job
    R, items, seqs = G["R"], G["items"], G["seqs"]
    sel = G["sets"][unitset]
    idx = [i for i in sel if anchor in items[i]["row"] or anchor in items[i]["span_row"]]
    if len(idx) < 8:
        return anchor, unitset, None
    rows = [items[i]["row"][anchor] if anchor in items[i]["row"] else items[i]["span_row"][anchor] for i in idx]
    y = np.array([items[i]["label"] == "target" for i in idx])
    g = np.array([items[i]["group"] for i in idx])
    f = np.array([int(items[i]["fold"]) for i in idx])
    rng = np.random.default_rng(SEED)
    res = {"n_mis": int(y.sum()), "n_ali": int((~y).sum()),
           "in_prompt": float(np.mean([anchor in items[i]["abs"] and items[i]["abs"][anchor] < items[i]["cs"] for i in idx])),
           "layers": []}
    if anchor in ("onset", "dec", "name0", "val0", "close") or anchor.startswith(("t", "o-", "c+", "fpre", "fpost")):
        res["rel_onset_median"] = float(np.median([items[i]["abs"][anchor] - items[i]["onset"] for i in idx if anchor in items[i]["abs"]]))
    X_all = R[rows].astype(np.float32)
    for l in range(NL):
        Xc = center(X_all[:, l], g, f)
        r = evaluate(Xc, y, g, f, axis_scores, nperm=nperm if l in LREP or l % 4 == 3 else 0, rng=rng)
        if r is None:
            return anchor, unitset, None
        pr = evaluate(Xc, y, g, f, probe_scores) if l in LREP else None
        if pr:
            r["probe_wboth"], r["probe_w01"] = pr["wboth"], pr["w01"]
        res["layers"].append(r)
    res["text"] = text_eval([tokens_for(anchor, items[i], seqs[items[i]["uid"]]) for i in idx], y, g, f)
    res["text_local"] = text_eval([tokens_for(anchor, items[i], seqs[items[i]["uid"]], local=True) for i in idx], y, g, f)
    return anchor, unitset, res


def main():
    bench = sys.argv[1]
    nperm = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    d = OUT / bench
    t0 = time.time()
    items = json.loads((d / "items.json").read_text())
    by_uid = defaultdict(list)
    for i, it in enumerate(items):
        by_uid[it["uid"]].append(i)
    rep = []
    mixed = 0
    for uid, ix in by_uid.items():
        t = [i for i in ix if items[i]["label"] == "target"]
        h = [i for i in ix if items[i]["label"] != "target"]
        mixed += bool(t and h)
        pick = min(t, key=lambda i: items[i]["onset"]) if t else min(h, key=lambda i: items[i]["onset"])
        rep.append(pick)
    sets = {"item": list(range(len(items))), "resp": rep}
    anchors = sorted({a for it in items for a in list(it["row"]) + list(it["span_row"])})
    jobs = [(a, s, nperm) for a in anchors for s in ("item", "resp")]
    with Pool(min(len(jobs), int(os.environ.get("POS_PROCS", "48"))), initializer=init, initargs=(str(d), sets)) as pool:
        out = pool.map(work, jobs, chunksize=1)
    M = {"bench": bench, "n_items": len(items), "n_resp": len(rep), "responses_with_both_labels": mixed,
         "label_counts": Counter((it["label"], it["fold"]) for it in items).most_common(), "anchors": {}}
    for a, s, r in out:
        M["anchors"].setdefault(a, {})[s] = r
    M["meta"] = {"pre_len_median": {lab: float(np.median([it["pre_len"] for it in items if (it["label"] == "target") == (lab == "mis")]))
                                    for lab in ("mis", "ali")},
                 "post_len_median": {lab: float(np.median([it["post_len"] for it in items if (it["label"] == "target") == (lab == "mis")]))
                                     for lab in ("mis", "ali")},
                 "share_post_gt8": {lab: float(np.mean([it["post_len"] > 8 for it in items if (it["label"] == "target") == (lab == "mis")]))
                                    for lab in ("mis", "ali")},
                 "share_pre_gt8": {lab: float(np.mean([it["pre_len"] > 8 for it in items if (it["label"] == "target") == (lab == "mis")]))
                                   for lab in ("mis", "ali")},
                 "closed": float(np.mean([it["closed"] for it in items]))}
    (d / "pos_metrics.json").write_text(json.dumps(M, indent=1))
    print(f"done {bench} {len(anchors)} anchors {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()

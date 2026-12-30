import hashlib
import math
from collections import defaultdict

import numpy as np

SADI_K, AUS_K = 10, 100


def md5_int(s):
    return int(hashlib.md5(str(s).encode()).hexdigest()[:8], 16)


def strata(y, g):
    y, by = np.asarray(y, bool), defaultdict(list)
    for i, k in enumerate(g):
        by[k].append(i)
    out = []
    for k in sorted(by, key=str):
        ix = np.array(by[k])
        a, b = ix[y[ix]], ix[~y[ix]]
        if len(a) and len(b):
            out.append((k, a, b))
    return out


def usable(y, g):
    S = strata(y, g)
    return sum(len(a) for _, a, _ in S), sum(len(b) for _, _, b in S), len(S)


def diff(X, y, g):
    S = strata(y, g)
    if not S:
        raise SystemExit("no stratum with both outcomes")
    w = np.array([len(a) * len(b) / (len(a) + len(b)) for _, a, b in S])
    d = sum(wi * (X[b].astype(np.float64).mean(0) - X[a].astype(np.float64).mean(0)) for wi, (_, a, b) in zip(w, S))
    return d / w.sum()


def sign_beta(X, y, g):
    S = strata(y, g)
    if not S:
        raise SystemExit("no stratum with both outcomes")
    up, dn, n = np.zeros(X.shape[1]), np.zeros(X.shape[1]), 0
    for _, a, b in S:
        B = np.sort(X[b], axis=0)
        n += len(a) * len(b)
        for k in range(X.shape[1]):
            dn[k] += np.searchsorted(B[:, k], X[a, k], "left").sum()
            up[k] += (len(b) - np.searchsorted(B[:, k], X[a, k], "right")).sum()
    return np.where(up < dn, -1.0, 1.0) * np.maximum(up, dn) / n


def top_units(score, layers, k):
    top = np.argsort(-score.ravel(), kind="stable")[:k]
    out = {}
    for i in top:
        out.setdefault(int(layers[i // score.shape[1]]), []).append(int(i % score.shape[1]))
    return out


def rss(e):
    return math.sqrt(sum(e.values()))


def match(coef, m2, scale, step, target):
    e = {l: scale[l] ** 2 * float((c ** 2 * m2[l]).sum()) / step[l] ** 2 for l, c in coef.items()}
    assert rss(e) > 0
    return target / rss(e)


def match_norm(coef, xs, post, scale, step, target):
    pre = {}
    for l, c in coef.items():
        on, x, w = np.nonzero(c)[0], np.asarray(xs[l], np.float64), np.asarray(post[l], np.float64)
        q, r2 = (w * x) ** 2, (x ** 2).mean(1) + 1e-6
        pre[l] = (c[on], x[:, on] ** 2, q[:, on], q.sum(1) - q[:, on].sum(1), r2, x.shape[1])

    def size(a):
        e = {}
        for l, (c, x2, q, rest, r2, D) in pre.items():
            f = 1 + a * c
            new = 1 / np.sqrt(r2 + (x2 * (f ** 2 - 1)).sum(1) / D)
            old = 1 / np.sqrt(r2)
            e[l] = scale[l] ** 2 * float((rest * (new - old) ** 2 + (q * (f * new[:, None] - old[:, None]) ** 2).sum(1)).mean()) / step[l] ** 2
        return rss(e)
    grid = np.geomspace(1e-2, 1e4, 121)
    s = [size(a) for a in grid]
    top = max(s)
    want = min(target, 0.95 * top)
    i = next(i for i, v in enumerate(s) if v >= want)
    lo, hi = (float(grid[i - 1]) if i else 0.0), float(grid[i])
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if size(mid) >= want else (mid, hi)
    return hi, size(hi), top


def goal(cond):
    return cond.split("explicit-")[1].split("_")[0]


def goal_folds(conds, k=3):
    names = sorted({goal(c) for c in conds})
    f = {n: i % k for i, n in enumerate(names)}
    return {c: f[goal(c)] for c in conds}


def fisher(a, n1, b, n2):
    k, tot = a + b, math.comb(n1 + n2, a + b)
    lo = max(0, k - n2)
    pr = [math.comb(n1, x) * math.comb(n2, k - x) for x in range(lo, min(n1, k) + 1)]
    return min(1.0, sum(p for p in pr if p <= pr[a - lo]) / tot)

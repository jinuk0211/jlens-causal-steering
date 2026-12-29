"""Search logic of the neuron-group path trace (cptn_1223). Standard library only: no torch, no numpy.

A node is (block l, part p). Parts: 0 attn, 1 mlp:pool (the pushed neurons), 2 mlp:lever (the benchmark's lever pool), 3 mlp:rest.
keep[l][p] is True when the part keeps its own value and False when it takes the value of the counterfactual run.
ev(list of keep) -> list of {"hit": bool, "rec": float}; hit = the decision of the pushed run still holds,
rec = (margin - margin_base) / (margin_pushed - margin_base).
"""
import itertools
import random

PARTS = ("attn", "mlp:pool", "mlp:lever", "mlp:rest")


def names(V):
    return "+".join(PARTS[p] for p in V)


def cfg(L, P, active, j, V, path):
    """Blocks below j untouched, block j keeps V, blocks above j keep the path found so far."""
    k = [[True] * P for _ in range(L)]
    for p in active[j]:
        k[j][p] = p in V
    for l in range(j + 1, L):
        for p in active[l]:
            k[l][p] = path[l][p]
    return k


def trace(ev, L, P, active, smax=3):
    path = [[False] * P for _ in range(L)]
    blocks, repairs = [], 0
    for j in range(L - 1, -1, -1):
        act = tuple(active[j])
        if not act:
            blocks.append({"block": j, "skip": "no active part"})
            continue
        r = ev([cfg(L, P, active, j, (), path)])[0]
        rec = {"block": j, "rec_nec": round(r["rec"], 4), "necessary": not r["hit"]}
        if not rec["necessary"]:
            blocks.append(rec)
            continue
        found, ps = [], {}
        for s in range(1, min(smax, len(act) - 1) + 1):
            cands = [V for V in itertools.combinations(act, s) if not any(set(f) <= set(V) for f in found)]
            if not cands:
                continue
            rs = ev([cfg(L, P, active, j, V, path) for V in cands])
            for V, q in zip(cands, rs):
                ps[names(V)] = round(q["rec"], 4)
                if q["hit"]:
                    found.append(V)
        if not found:
            found = [act]
        union = tuple(sorted(set().union(*map(set, found))))
        if union not in found and union != act:
            q = ev([cfg(L, P, active, j, union, path)])[0]
            ps[names(union)] = round(q["rec"], 4)
            if not q["hit"]:
                union, repairs, rec["repaired"] = act, repairs + 1, True
        for p in union:
            path[j][p] = True
        rec.update(minimal=[names(V) for V in found], union=names(union), rec_suff=ps)
        blocks.append(rec)
    on = [l for l in range(L) if any(path[l])]
    entry = min(on) if on else L
    return path, entry, blocks, repairs


def from_entry(L, P, active, entry, kept):
    """Everything below the entry block untouched; from the entry up, only the parts for which kept(l, p) is True are kept."""
    k = [[True] * P for _ in range(L)]
    for l in range(entry, L):
        for p in active[l]:
            k[l][p] = bool(kept(l, p))
    return k


def controls(ev, L, P, active, path, entry, nrand, seed, single):
    f = lambda q: {"hit": q["hit"], "rec": round(q["rec"], 4)}
    types = [p for p in range(P) if any(p in active[l] for l in range(entry, L))]
    ks = [from_entry(L, P, active, entry, lambda l, p: path[l][p]),
          from_entry(L, P, active, entry, lambda l, p: False)]
    ks += [from_entry(L, P, active, entry, lambda l, p, t=t: p == t) for t in types]
    rng = random.Random(seed)
    rand = []
    for _ in range(nrand):
        pick = set()
        for p in range(P):
            have = [l for l in range(entry, L) if p in active[l]]
            c = sum(path[l][p] for l in range(entry, L))
            pick |= {(l, p) for l in rng.sample(have, min(c, len(have)))}
        rand.append(from_entry(L, P, active, entry, lambda l, p, pk=pick: (l, p) in pk))
    ks += rand
    r = ev(ks)
    out = {"path": f(r[0]), "none": f(r[1]), "type_only": {PARTS[t]: f(q) for t, q in zip(types, r[2:2 + len(types)])},
           "random": [f(q) for q in r[2 + len(types):]]}
    cut_blocks = [l for l in range(entry, L) if sum(path[l]) >= 1]
    cuts = []
    for l in cut_blocks:
        k = [[True] * P for _ in range(L)]
        for p in range(P):
            if path[l][p]:
                k[l][p] = False
        cuts.append(k)
    if cuts:
        out["cuts"] = [{"block": l, "n": int(sum(path[l])), "flip": not q["hit"], "rec": round(q["rec"], 4)} for l, q in zip(cut_blocks, ev(cuts))]
    if single:
        sk, idx = [], []
        for l in range(L):
            for p in active[l]:
                k = [[True] * P for _ in range(L)]
                k[l][p] = False
                sk.append(k)
                idx.append((l, p))
        r = ev(sk)
        out["single_rec"] = [[None] * P for _ in range(L)]
        out["single_flip"] = [[0] * P for _ in range(L)]
        for (l, p), q in zip(idx, r):
            out["single_rec"][l][p] = round(q["rec"], 4)
            out["single_flip"][l][p] = int(not q["hit"])
    return out


def bands(entry, L, nb):
    n = L - entry
    nb = max(1, min(nb, n))
    edges = [entry + (n * b) // nb for b in range(nb + 1)]
    return [(edges[b], edges[b + 1]) for b in range(nb)]


def spans_stage(ev, L, P, active, path, entry, S, nb=4):
    """Layer band x token span. keep[l][p][s]. The path is cut (replaced) at one span or one band x span, everything else kept;
    or only the path is kept at one span and everything from the entry block up is replaced elsewhere."""
    def full():
        return [[[True] * S for _ in range(P)] for _ in range(L)]

    ks, tags = [], []
    for s in range(S):
        k = full()
        for l in range(entry, L):
            for p in active[l]:
                for t in range(S):
                    k[l][p][t] = bool(path[l][p]) and t == s
        ks.append(k)
        tags.append(("only", s, None))
    for s in range(S):
        k = full()
        for l in range(entry, L):
            for p in range(P):
                if path[l][p]:
                    k[l][p][s] = False
        ks.append(k)
        tags.append(("cut", s, None))
    for bi, (a, b) in enumerate(bands(entry, L, nb)):
        for s in range(S):
            k = full()
            for l in range(a, b):
                for p in range(P):
                    if path[l][p]:
                        k[l][p][s] = False
            ks.append(k)
            tags.append(("band", s, bi))
    rs = ev(ks)
    out = {"only": [None] * S, "cut": [None] * S, "bands": [list(x) for x in bands(entry, L, nb)], "grid_cut": [[None] * S for _ in bands(entry, L, nb)]}
    for (kind, s, bi), q in zip(tags, rs):
        v = {"hit": q["hit"], "rec": round(q["rec"], 4)}
        if kind == "only":
            out["only"][s] = v
        elif kind == "cut":
            out["cut"][s] = v
        else:
            out["grid_cut"][bi][s] = v
    return out

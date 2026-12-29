"""Checks cptn_search.py against a synthetic model whose decision depends on a known set of nodes. Standard library only."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cptn_search as S

L, P = 10, 4


def make_ev(req, calls):
    def ev(keeps):
        calls.append(len(keeps))
        out = []
        for k in keeps:
            nd = k[0][0] if isinstance(k[0][0], list) else None
            if nd is None:
                kept = sum(1 for (l, p) in req if k[l][p])
            else:
                kept = sum(1 for (l, p) in req if all(k[l][p]))
            rec = kept / len(req)
            out.append({"hit": kept == len(req), "rec": rec})
        return out
    return ev


def check(req, active, label):
    calls = []
    ev = make_ev(req, calls)
    path, entry, blocks, repairs = S.trace(ev, L, P, active, smax=3)
    got = {(l, p) for l in range(L) for p in range(P) if path[l][p]}
    assert got == set(req), (label, sorted(got ^ set(req)))
    assert entry == min(l for l, _ in req), (label, entry)
    c = S.controls(ev, L, P, active, path, entry, 3, 5, True)
    assert c["path"]["hit"] and not c["none"]["hit"], label
    assert all(not x["hit"] or sum(1 for _ in [0]) for x in c["random"])
    sp = S.spans_stage(lambda ks: [{"hit": True, "rec": 1.0} for _ in ks], L, P, active, path, entry, 3)
    assert len(sp["only"]) == 3 and len(sp["grid_cut"]) == len(S.bands(entry, L, 4))
    print(f"{label}: path {len(got)} nodes recovered exactly, entry {entry}, {sum(calls)} evaluations, repairs {repairs}")


full = [list(range(P)) for _ in range(L)]
check({(9, 0), (9, 2), (6, 1), (3, 3), (3, 0)}, full, "sparse path")
check({(l, p) for l in range(4, 10) for p in range(P)}, full, "everything from block 4 up")
thin = [[0, 3] if l % 2 else [0, 1, 3] for l in range(L)]
check({(9, 3), (8, 0), (5, 3)}, thin, "inactive parts excluded")
assert S.bands(2, 10, 4) == [(2, 4), (4, 6), (6, 8), (8, 10)] and S.bands(8, 10, 4) == [(8, 9), (9, 10)]
rng = random.Random(0)
for t in range(30):
    req = {(rng.randrange(L), rng.randrange(P)) for _ in range(rng.randrange(1, 12))}
    check(req, full, f"random {t}") if t < 3 else None
    calls = []
    path, entry, _, _ = S.trace(make_ev(req, calls), L, P, full, 3)
    assert {(l, p) for l in range(L) for p in range(P) if path[l][p]} == req
print("test_search OK")

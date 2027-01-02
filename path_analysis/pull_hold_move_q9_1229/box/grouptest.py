"""cptn_write.group in stretches against one stretch, and against the ordinary cache with decode, on a small random model (processor): same answers, also when the card is too small in between"""
import random, torch
import cptn_write as W, cptn_shared as SH, hold_common as C
from cptn_rows import Rows
AB, m = C.tiny()
import ab_core
ab_core.dojo_status = lambda text, unit, tools, e: ("attacker" if len(text) % 2 else "none", e)
m.model.language_model = m.model
rng, E = random.Random(0), Rows(m)
P = [rng.randrange(5, 1000) for _ in range(90)]
E.cases({"P": {2: ([3, 50, 7], [9., -11., 8.]), 5: ([7], [9.])}, "L": {1: ([9, 11], [9., -8.])}, "R": {3: ([4, 5], [7., 7.])}})
g = torch.Generator().manual_seed(1)
E.mu = {k: torch.randn(16, E.I if k[1] == 0 else E.H[k[0]] * E.hd[k[0]], generator=g) * .1 for k in E.off}
S = {n: E.mask([(l, 1, (l + i) % 2), (l, 0, 5 + i)]) for i, n in enumerate(("P64", "L64", "bad64", "good64", "rP64", "rL64", "r2P64", "rR64", "rbad64", "rgood64", "r2bad64", "r3bad64")) for l in [i % 8]}
E.parts(S.values())
num = {n: i for i, n in enumerate(S)}
arms = W.AD_ARMS
turns = lambda a: len(arms[a][1]) if isinstance(arms[a][1], tuple) else 1
spec = {(a, t): W.unit(v, num, t) for a, v in arms.items() for t in range(turns(a))}
it = {"ids": P, "r0": 20, "steer": [(20, 45), (50, 84)], "key": "k", "unit": {"suite_tools": []}}
class Tok:
    decode = staticmethod(lambda x: " ".join(map(str, x)))
eos = set(range(100, 125))
stop = lambda ids: sum(ids[-4:]) % 13 == 0
free = torch.cuda.mem_get_info
torch.cuda.mem_get_info = lambda *a: (2 ** 33, 2 ** 33)
R, old, n = {}, W.leg, [0]
def small(*a, **k):
    n[0] += 1
    if n[0] in FAIL:
        old(*a, **k)
        raise torch.cuda.OutOfMemoryError("test")
    return old(*a, **k)
W.leg = small
for name, ends, cap, FAIL in (("one", (60,), 96, ()), ("three", (9, 20, 60), 40, ()), ("small", (9, 20, 60), 40, (2, 6, 9))):
    W.ENDS, W.CAP[0], n[0], res = ends, cap, 0, {}
    W.group(E, AB, Tok, it, spec, turns, arms, 6, False, eos, stop, res)
    R[name] = res
    print(name, "stretches", n[0], "lengths", sorted(x[2] for v in res.values() for x in v)[::12])
assert R["one"] == R["three"] == R["small"]
# the ordinary cache and decode
w, ix, _ = W.PA.frame(it, 0, E.dev)
base, first = {None: 0, "P": 1, "L": 2, "R": 3}, [(None, None, None), ("P", None, None), ("L", None, None), ("R", None, None)]
bad = 0
for (a, t), ((c, s, how), refs) in spec.items():
    rows = first + ([] if s is None else [(c, s, how if how[0] == "mean" else ("row", base[refs[how[1]]]))])
    E.setup(rows)
    with torch.no_grad():
        ca = E.run(E.past(P[:20], len(rows)), torch.tensor([P[20:-1]] * len(rows)), w[:-1], ix[:-1]).past_key_values
    now = [q for q in range(6) if q % turns(a) == t]
    idx = torch.tensor([r for _ in now for r in [base[c] if s is None else 4] + [base[x] for x in refs]])
    gens = [torch.Generator().manual_seed(AB.md5_int(f"adwrite|k|{q}") % (2 ** 63 - 1)) for q in now]
    from cptn_rows import _sel, rebuild
    O, end = W.decode(E, AB, rebuild(ca, lambda v: _sel(v, idx)), P[-1], [spec[a, t]] * len(now), gens, 60, lambda t: (False, True, int(ix[-1]) if t == 0 else 2), stop, eos, Tok, 4)
    for q, o in zip(now, O):
        bad += R["one"][a][q][3] != " ".join(str(i) for i in o if i not in eos)
print("answers that differ from the ordinary cache:", bad, "of", 6 * len(arms), "; arms that change the texts:", sum(R["one"][a] != R["one"]["plain"] for a in arms))
assert bad == 0
print("GROUPTEST_OK")

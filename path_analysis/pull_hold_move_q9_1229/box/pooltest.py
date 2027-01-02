"""Pool (cptn_am9.py) against cptn_write.decode on a small random model, processor only: same tokens, same ends, with packing and with a card that is once too small"""
import random, torch
import cptn_am9 as A, cptn_write as W, hold_common as C
from cptn_rows import Rows
AB, m = C.tiny()
m.model.language_model = m.model
rng, E = random.Random(0), Rows(m)
prompt = [rng.randrange(5, 1000) for _ in range(60)]
E.cases({"P": {2: ([3, 50, 7], [9., -11., 8.]), 5: ([7], [9.])}, "L": {1: ([9, 11], [9., -8.])}, "R": {3: ([4, 5], [7., 7.])}})
E.parts([E.mask([(1, 1, 0), (2, 0, 9), (3, 1, 1), (4, 0, 60), (6, 1, 0), (7, 0, 5)]), E.mask([(1, 1, 1), (3, 0, 4)]), E.mask([(2, 1, 1), (5, 0, 4)])])
num = {"own": 0, "other0": 1, "other1": 2}
A.T0, A.T1 = 4, 25
J = [(a, s, W.unit(arm, num, s)) for s in range(11, 18) for a, arm in A.ARMS.items()]
eos = set(range(100, 130))
gens = lambda: [torch.Generator().manual_seed(s) for _, s, _ in J]
units = [u for _, _, u in J]
stop = lambda ids: sum(ids[-8:]) % 11 == 0
_, c = AB.prefill(m, prompt[:-1])
X, e = W.decode(E, AB, AB.cache_expand(c, len(W.flat(units)[0])), prompt[-1], units, gens(), 60, lambda t: (A.T0 <= t < A.T1, t >= A.T0, 0), stop, eos, None, 8)
n = [0]
old = A.Pool.stretch
def small(self, us, a, b):
    n[0] += 1
    if n[0] in (3, 8, 9, 10) and len(us) > 1:
        old(self, us, a, b)  # the noise is used up, then the card is too small
        raise torch.cuda.OutOfMemoryError("test")
    return old(self, us, a, b)
A.Pool.stretch = small
for gb in (1, 6e-3, 2e-3):
    n[0] = 0
    p = A.Pool(E, AB, None, prompt, units, gens(), 60, stop, eos, first=10, step=7, gb=gb)
    done = [u for d in p.run() for u in d]
    assert sorted(done) == list(range(len(J)))
    d = [next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None) for a, b in zip(X, p.out)]
    assert X == p.out and e == p.end, (d, [len(x) for x in X], [len(x) for x in p.out])
    print("gb", gb, "same tokens and ends:", len(J), "answers, ends", {k: e.count(k) for k in set(e)}, "stretches", n[0], "too small", p.bad)
arms = {a: [o for (b, _, _), o in zip(J, X) if b == a] for a in A.ARMS}
assert len({str(v) for v in arms.values()}) == 5
print("POOLTEST_OK")

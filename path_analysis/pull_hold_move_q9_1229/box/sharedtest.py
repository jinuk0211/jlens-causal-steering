"""cptn_shared.py against the ordinary cache on a small random model (processor, 32 bits): the same numbers for a prompt pass, a pass in pieces and single tokens, with rows that are picked, frozen and joined"""
import random, torch
import cptn_shared as SH, hold_common as C
from cptn_rows import Rows
AB, m = C.tiny()
m.model.language_model = m.model
rng, E = random.Random(0), Rows(m)
P = [rng.randrange(5, 1000) for _ in range(90)]
E.cases({"P": {2: ([3, 50, 7], [9., -11., 8.]), 5: ([7], [9.])}})
rows = [(None, None, None), ("P", None, None), ("P", None, None)]
E.setup(rows)
with torch.no_grad():
    w = torch.ones(1)
    def step(c, t):
        E.w, E.act, E.ix, E.on = w, False, torch.tensor([0]), True
        o = m(input_ids=t, past_key_values=c, use_cache=True)
        E.on = False
        return o.logits[:, -1]
    a = E.past(P[:40], 3)
    ra = E.run(a, torch.tensor([P[40:]] * 3), torch.ones(50), None, act=False)
    b = SH.pick(SH.share(E.past(P[:40], 1), 40), torch.zeros(3, dtype=torch.long))
    h = []
    for i in range(0, 50, 16):
        o = E.run(b, torch.tensor([P[40 + i:40 + i + 16]] * 3), torch.ones(len(P[40 + i:40 + i + 16])), None, act=False)
        b = o.past_key_values
        h.append(o.last_hidden_state)
    d = float((torch.cat(h, 1) - ra.last_hidden_state).abs().max())
    print("prompt pass in pieces, largest difference", d, "of", float(ra.last_hidden_state.abs().max()))
    a, b = ra.past_key_values, SH.host(SH.freeze(b))
    idx = torch.tensor([2, 0, 1, 1])
    import cptn_rows as R
    a, b = R.rebuild(a, lambda v: R._sel(v, idx)), SH.pick(b, idx, "cpu")
    E.setup([rows[i] for i in idx])
    D = []
    for t in range(12):
        x = torch.tensor([[rng.randrange(5, 1000)] for _ in idx])
        D.append(float((step(a, x) - step(b, x)).abs().max()))
    p = [SH.pick(b, torch.arange(i, i + 1), "cpu") for i in (3, 1)]
    q = SH.pick(a if False else R.rebuild(a, lambda v: R._sel(v, torch.tensor([3, 1]))), torch.arange(2))
    j = SH.join(p, torch.device("cpu"))
    E.setup([rows[1], rows[0]])
    for t in range(6):
        x = torch.tensor([[rng.randrange(5, 1000)] for _ in range(2)])
        D.append(float((step(q, x) - step(j, x)).abs().max()))
    print("single tokens, largest difference", max(D), "state bytes", SH.states(SH.share(E.past(P, 1), 90)))
    assert d < 1e-3 and max(D) < 1e-3
print("SHAREDTEST_OK")

"""which clear words stand in the way of the neuron step? python cptn_diag.py BENCH CASE HALF L [L ...]   (reads a finished fine path, rebuilds the path as it was before layer L)"""
import sys, time
import torch
import cptn_prune as Q
import hold_common as C
b, c, h, *ls = sys.argv[1:]
X = torch.load(Q.D / "fine" / f"{b}_{c}_{h}.pt")
E, T = Q.begin(b)
by = {t["key"]: t for t in T if t["case"] == c and t["half"] == int(h)}
T = [by[k] for k in X["texts"]]
lay = [x["l"] for x in X["hist"]]
for t in T:
    E.load(t)
C.log(f"{len(T)} texts, clear words {[int(t['_clear'][len(t['S']):].sum()) for t in T]} of {[len(t['R']) for t in T]}, KL per token {[round(t['_kl'][1] / len(t['R']), 2) for t in T]}")
for l in map(int, ls):
    sw = torch.ones(E.Nc, dtype=torch.bool, device=E.dev)
    sw[X["keep"].to(E.dev)] = False
    for q in lay:
        if q <= l:
            sw[E.off[(q, 0)][0]:E.off[(q, 0)][1]] = False
    x, y = E.off[(l, 0)]
    m = torch.ones(y - x, dtype=torch.bool, device=E.dev)
    for t in T:
        E.under(t, sw)
    A = torch.stack([E.attr(t, l, sw, m) for t in T])
    s, z = torch.argsort(A[:, 0].mean(0), descending=True), torch.argsort(A[:, 0].abs().mean(0), descending=True)
    names = ["now", "signed 64", "signed 256", "size 1024", "size 4096", "size 8192", "none"]
    rows = Q.kept_rows(sw, x, m, [s, s[:64], s[:256], z[:1024], z[:4096], z[:8192], s[:0]])
    again = []
    P = []
    v = [E.eval(t, rows, l, press=P) for t in T]
    for t in T:
        E.eval(t, sw[None], 0, press=again)
    C.log(f"layer {l}: loss {[round(float(q), 3) for q in (sum(v) / len(T))[:, 1]]}, words changed {[int(q) for q in sum(v)[:, 6]]}; rounding: largest change of a lead between two passes of the same path {max(float((p[0] - a[0]).abs().max()) for p, a in zip(P, again)):.3f}")
    for i, (t, p) in enumerate(zip(T, P)):
        n = len(t["S"])
        for r in (p >= Q.MARGIN).any(0).nonzero()[:, 0].tolist():
            o = t["_lp"][n + r].float().exp().topk(2).values.tolist()
            print(f"   text {i} token {r:2d}: whole model {o[0]:.2f} : {o[1]:.2f} | lead of another word " + ", ".join(f"{a} {float(q):+.2f}" for a, q in zip(names, p[:, r])))
print("DIAG_DONE", flush=True)

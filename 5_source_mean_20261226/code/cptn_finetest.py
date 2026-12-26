"""the whole neuron step (command fine) on a tiny random model, CPU, once with every branch forced: python cptn_finetest.py [--model=g4]   (PRUNE_DIR=prune_fakefine)"""
import os, random, sys
import torch
import cptn_prune as Q
import hold_common as C
assert Q.D.name.startswith("prune_fakefine")
rng = random.Random(0)
if C.WHICH == "g4":
    import cptn_gemma as G
    E = G.Gem(G.tiny())
else:
    m = C.tiny()[1]
    m.model.language_model = m.model
    E = Q.Prune(m)
r = lambda n: [rng.randrange(1024) for _ in range(n)]
E.spec = lambda e: None if e is None else {2: torch.zeros(E.I if E.at_mlp else 64).index_fill_(0, torch.tensor([3, 50]), .7)}
def text(i, case):
    p = case == "P"
    return {"key": f"k{i}", "unit": f"u{i}", "case": case, "half": 0, "prefix": r(40), "reg": r(120), "src": list(range(80)), "S": [3, 20, 60], "R": [85, 99, 110, 119], "edit": "x" if p else None,
            "ref_src": None if p else r(80), "ref_prefix": None, "ref_edit": not p}
for sub in ("search", "fine"):
    (Q.D / sub).mkdir(parents=True, exist_ok=True)
for f in [*(Q.D / "tidy").glob("*.pt"), *(Q.D / "part").glob("*.pt")]:
    f.unlink()
Q.Prune.joint = bool(os.environ.get("JOINT"))
for case in os.environ.get("CASES", "MP"):
    E.mean = None
    T = [text(i, case) for i in range(3)]
    Q.begin = lambda bench: (E, [dict(t) for t in T])
    for t in T:
        E.load(t)
    if os.environ.get("MEAN"):  # one value per part, the same for all texts; do the swapped parts really get it?
        E.mean = {k: sum(t["_ref"][k].mean(0) for t in T)[None] / len(T) for k in T[0]["_ref"]}
        for t in T:
            E.load(t)
            seen = {}
            E.use(t)
            E.sw, E.sink = torch.ones(1, E.Nc, dtype=torch.bool), lambda k, y: seen.__setitem__(k, y[0, E.src].clone())
            E.hidden(t, 1)
            E.sw, E.sink = None, None
            assert set(seen) == set(E.mean) and all((seen[k] == E.mean[k]).all() for k in seen)
        print("MEAN_OK", len(seen))
    own = E.edits(T[0]) if case == "P" else torch.zeros(E.Nc, dtype=torch.bool)
    sw = torch.zeros(E.Nc, dtype=torch.bool)
    hist = [{"l": l, "mlp": 1, "heads": E.H[l]} for l in range(E.L - 1, -1, -1)]
    nodes = [(l, 0, -1) for l in range(E.L)]
    Q.save({"keep": (~sw).nonzero()[:, 0], "edited": own.nonzero()[:, 0], "texts": [t["key"] for t in T], "hist": hist, "nodes": nodes, "need": torch.rand(len(nodes), 8, generator=torch.Generator().manual_seed(0))}, Q.D / "search" / f"ad_{case}_0_R.pt")
    if Q.Prune.joint:  # the search itself, judged inside SOURCE too
        Q.search("ad", case, 0, "J")
        X = torch.load(Q.D / "search" / f"ad_{case}_0_J.pt")
        print("SEARCH_J_OK", case, len(X["keep"]), [round(x, 3) for x in X["own"]])
        assert max(X["own"][:2]) <= Q.TAU + .01
    for few, tau2, margin, order in ((512, .3, .1, "signed"), (3, .25, .0005, "signed"), (3, .3, .1, "token")):  # the second: every layer is "too many" and nearly every word is protected; the third: a poor order, so that refill is used
        os.environ["ORDERS"] = order
        Q.FEW, Q.TAU2, Q.MARGIN, Q.SURE = few, tau2, margin, 3 * margin
        for f in [*(Q.D / "tidy").glob("*.pt"), *(Q.D / "part").glob("*.pt")]:
            f.unlink()
        Q.fine("ad", case, 0)
        X = torch.load(Q.D / "fine" / f"ad_{case}_0.pt")
        assert X["own"][1] <= max(tau2, X["base"]) + .01, X["own"]
        print("RUN", case, few, "orders used", sorted({h["order"] for h in X["hist"]}), "neurons", sum(h["kept"] for h in X["hist"]), "loss", round(X["own"][1], 3))
print("FINE_TEST_OK")

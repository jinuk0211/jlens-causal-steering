"""python cptn_cut.py NAME [--model=..]: a finished neuron path that was stuck in a layer (more than 1,000 neurons) goes on from that layer with the present version of the neuron step: the layers above
it stay as they were found (part/NAME.pt), the old result moves to fine_v4. A path without such a layer stays as it is. Ends with cont_NAME.done"""
import json, os, sys
import torch
import cptn_prune as Q


def cut(name):
    D = Q.D
    X, S = torch.load(D / "fine" / f"{name}.pt"), torch.load(D / "search" / f"{name}_R.pt")
    n = len(X["weight"])
    if (D / "layout.json").exists():
        off = {l: (a, b) for l, g, a, b in json.load(open(D / "layout.json")) if g == 0}
    else:
        assert n == 295808
        off = {l: (l * 9216 + 16 * l + 16 * sum(i % 4 != 3 for i in range(l)),) for l in range(32)}
        off = {l: (a, a + 9216) for l, (a,) in off.items()}
    stuck = [h["l"] for h in X["hist"] if h["kept"] > 1000]
    if not stuck or X["hist"][0]["l"] == stuck[0]:
        return print(name, "has no layer to go on from")
    sw, own, was = torch.ones(n, dtype=torch.bool), torch.zeros(n, dtype=torch.bool), torch.ones(n, dtype=torch.bool)
    sw[X["keep"]], own[X["edited"]], was[S["keep"]] = False, True, False
    here = lambda s, l: int((~s & ~own)[off[l][0]:off[l][1]].sum())
    assert all(here(sw, h["l"]) == h["kept"] and here(was, h["l"]) == h["n"] for h in X["hist"])
    hist = [h for h in X["hist"] if h["l"] > stuck[0]]
    for h in X["hist"][len(hist):]:
        a, b = off[h["l"]]
        sw[a:b], X["weight"][a:b] = was[a:b], 0
    for d in ("part", "fine_v4"):
        (D / d).mkdir(exist_ok=True)
    Q.save({"sw": sw, "hist": hist, "weight": X["weight"], "now": hist[-1]["loss"], "base": X["base"], "was": min(h["flips_before"] for h in X["hist"])}, D / "part" / f"{name}.pt")
    if (D / f"fine_{name}.done").exists():
        os.replace(D / f"fine_{name}.done", D / "fine_v4" / f"fine_{name}.done")
    os.replace(D / "fine" / f"{name}.pt", D / "fine_v4" / f"{name}.pt")
    print(name, f"goes on at L{stuck[0]};", len(hist), "layers done, neurons there", sum(h["kept"] for h in hist), flush=True)


if __name__ == "__main__":
    name = sys.argv[1]
    if not (Q.D / "fine_v4" / f"{name}.pt").exists():  # else: a run that was stopped after the cut
        cut(name)
    if not (Q.D / f"fine_{name}.done").exists():
        b, c, h = name.split("_")
        Q.fine(b, c, int(h))
    (Q.D / f"cont_{name}.done").write_text("ok")

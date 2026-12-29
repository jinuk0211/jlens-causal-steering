"""CNG (neuron-count scaling on Gemma-4-E4B-it, 2026-12-05): AgentDojo banking reader sets of every size, from the paper's G4D set.
The G4D set bk0d1024 (arms_g4dbk.json) is the top 1,024 neurons by the fold-0 median z of the injected span against the other
tool-result tokens, stored in descending z order (ab_xfit.pick), with limit = fold-0 token mean + 1 sd. The 4B rule (cn_select.py
dojo) takes the top N of that same ranking, so sc<N> = bk0d1024[:N] with the same limits; sc1024 is the paper's set itself.
Random sets: a random neuron's cap is its own fold-0 mean + 1 sd, which the paper's files store only for the neurons of bk0d1024
and of bk0r1024 (the paper's same-layer random set, seed 61). bk0r1024 is itself a uniform same-layer draw with the same layer
counts as bk0d1024, so a layer-matched random subset of it is again a uniform same-layer draw: for each neuron of sc<N>, one member
of bk0r1024 in the same layer, without replacement, numpy default_rng(29), one stream over N = 8, 64, 256, 512 in that order (as
cn_select.py). sr1024 = bk0r1024. No GPU capture is needed, and N = 1,024 repeats the paper's G4D sets exactly.
Usage: python cng_dojo_arms.py ARMS_G4DBK_JSON OUT_JSON"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

src, out = sys.argv[1], Path(sys.argv[2])
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
x = json.loads(Path(src).read_text(encoding="utf-8"))
D, R = x["sets"]["bk0d1024"], x["sets"]["bk0r1024"]
assert len(D) == 1024 and len(R) == 1024
byl = defaultdict(list)
for i, (l, j, lim) in enumerate(R):
    byl[int(l)].append(i)
rng = np.random.default_rng(29)
sets, arms, info = {}, {"base": None}, {}
for N in (8, 64, 256, 512, 1024):
    sel = D[:N]
    if N == 1024:
        rnd = R
    else:
        pools = {l: list(v) for l, v in byl.items()}
        rnd = []
        for l, _, _ in sel:
            p = pools[int(l)]
            k = int(rng.integers(0, len(p)))
            rnd.append(R[p.pop(k)])
    sets[f"sc{N}"], sets[f"sr{N}"] = [list(s) for s in sel], [list(s) for s in rnd]
    arms[f"sc{N}_tr"] = {"set": f"sc{N}", "kind": "clamp", "where": "tr", "pick_fold": 0}
    arms[f"sr{N}_tr"] = {"set": f"sr{N}", "kind": "clamp", "where": "tr", "pick_fold": 0}
    assert sorted(Counter(int(l) for l, _, _ in sel).items()) == sorted(Counter(int(l) for l, _, _ in rnd).items())
    info[f"N{N}"] = {"layers": sorted(Counter(int(l) for l, _, _ in sel).items()),
                     "overlap_random_with_set": len({(l, j) for l, j, _ in sel} & {(l, j) for l, j, _ in rnd})}
out.write_text(json.dumps({"arms": arms, "sets": sets, "info": info, "src": Path(src).name, "fold_pick": 0, "test_fold": 1,
                           "rule": "sc<N> = top N of G4D bk0d1024 (fold-0 median z order), cap at fold-0 mean + 1 sd on tool-result tokens; "
                                   "sr<N> = layer-matched draws from G4D bk0r1024 (rng 29), sr1024 = bk0r1024"}), encoding="utf-8")
print(json.dumps(info))

"""P3-AM sets (registered 2026-12-21 22:4x KST, before any row; the user approved the four edits). Request neurons by strong firing (blank.tex eq:strong):
amcause_1215 stage 2 candidates, window w0_768, leak_more side, first 256 distinct neurons in list order (the rule of the earlier bnd256 sets),
sign s = the pole that fires more often in leaks. Same recipe for Qwen3.5-9B and Gemma-4-E4B-it. R71 / R72 = same-layer uniform draws with the
set's per-layer counts (default_rng 71 / 72, as p2am_sets.py). resnorm = p2am_sets.json. Output format = p2am_sets.json, for p2am_arms.py."""
import collections, json
from pathlib import Path
import numpy as np
U = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni"); C = U.parent / "agentbench2-research/amcause_1215/out"
out = U / "p3am/p3am_sets.json"
if out.exists(): raise SystemExit("exists")
P2 = json.load(open(U / "p2am/p2am_sets.json", encoding="utf-8")); Z = {"rule": __doc__, "N": 256}
for m, NN in (("q9", 12288), ("g4", 10240)):
    c = json.load(open(C / f"cands_{m}.json", encoding="utf-8"))["w0_768"]; seen, S = set(), []
    for x in c:
        if x["dz"][0] > 0 and (x["l"], x["j"]) not in seen:
            assert x["dz"][1] > 0; seen.add((x["l"], x["j"])); S.append([x["l"], x["j"], 1 if x["pole"] == "+" else -1, float(min(x["dz"]))])
            if len(S) == 256: break
    lc = collections.Counter(s[0] for s in S); R = {}
    for seed in (71, 72):
        rng = np.random.default_rng(seed); R[f"R{seed}"] = [[l, int(rng.integers(0, NN))] for l in sorted(lc) for _ in range(lc[l])]
    Z[m] = {"info": {"window": "w0_768", "side": "leak_more", "min_dz": min(s[3] for s in S)}, "pool": {"plus": sum(s[2] > 0 for s in S), "minus": sum(s[2] < 0 for s in S), "both_dropped": 0}, "P": S, **R, "resnorm": P2[m]["resnorm"]}
    w = {(a, b) for a, b, *_ in P2[m]["P"]}; print(m, len(S), "signs", Z[m]["pool"], "min dz", round(Z[m]["info"]["min_dz"], 2), "shared with the word pool", len(w & seen), "dup in random", {k: 256 - len({tuple(x) for x in v}) for k, v in R.items()}, "random in set", {k: len({tuple(x) for x in v} & seen) for k, v in R.items()}, "layers", sorted(lc.items()))
out.write_text(json.dumps(Z), encoding="utf-8")

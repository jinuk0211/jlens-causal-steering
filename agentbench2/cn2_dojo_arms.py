"""AgentDojo banking reader-count arms for Qwen3.5-9B (X22) and Gemma-4-E4B-it (G4D), as the 4B run (cn_select.py dojo):
readers = the top N of the registered fold-0 ranking (bk0d1024 keeps the order of ab_xfit.pick, median z descending), cap = the
registered limit (fold-0 tool-result token mean + 1 sd); random = the first N of the registered same-layer random set bk0r1024
(drawn element by element, so every prefix is layer-matched to the same prefix of the readers). N = 8, 64, 256, 512; 1,024 = the
registered arms, already run with the base. Arm names <pre>d<N>_tr / <pre>r<N>_tr, sets <pre>d<N> / <pre>r<N>.
Usage: python cn2_dojo_arms.py SRC_ARMS PREFIX OUT_JSON"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

NS = (8, 64, 256, 512)


def main(src, pre, out):
    raw = Path(src).read_bytes()
    x = json.loads(raw)
    d, r = x["sets"]["bk0d1024"], x["sets"]["bk0r1024"]
    if not (len(d) == len(r) == 1024 and all(a[0] == b[0] for a, b in zip(d, r)) and x["arms"]["bk0d1024_tr"]["pick_fold"] == 0):
        raise SystemExit("registered sets are not 1,024 layer-matched fold-0 sets")
    sets, arms, info = {}, {}, {"source": Path(src).name, "source_md5": hashlib.md5(raw).hexdigest(), "seed_of_random": x.get("seed")}
    for N in NS:
        sets[f"{pre}d{N}"], sets[f"{pre}r{N}"] = d[:N], r[:N]
        for k in "dr":
            arms[f"{pre}{k}{N}_tr"] = {"set": f"{pre}{k}{N}", "kind": "clamp", "where": "tr", "pick_fold": 0}
        info[f"N{N}"] = {"layers": sorted(Counter(l for l, *_ in d[:N]).items()), "readers_first": [f"L{l}/N{j}" for l, j, _ in d[:4]]}
    p = Path(out)
    if p.exists():
        raise SystemExit(f"{p} exists; not overwriting")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"arms": arms, "sets": sets, "info": info, "fold": 0,
                             "note": "cn2 banking episodes on the fold-1 user tasks, prefixes of the registered 1,024 sets"}), encoding="utf-8")
    print(json.dumps({"out": str(p), "sets": {k: len(v) for k, v in sets.items()}, "md5": info["source_md5"]}))


if __name__ == "__main__":
    main(*sys.argv[1:])

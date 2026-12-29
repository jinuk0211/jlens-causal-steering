import json, sys
from collections import Counter
from pathlib import Path
import numpy as np

CODE = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
sys.path.insert(0, str(CODE))
import tw_stats as T
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[1]
ARMS = {"q9": ROOT / "out/arms_s0fp256.json", "q4": ROOT / "out/q4/arms_s0fp256xq4.json", "g4": ROOT / "out/g4/arms_s0fp256g4.json"}
STATS = {"q9": ROOT / "out/pf_stats.npz", "q4": ROOT / "out/q4/pf_stats.npz", "g4": ROOT / "out/g4/pf_stats.npz"}
STEMS = ("fail", "error", "unavail", "broken", "denied", "timeout", "unable")


def norm(s):
    return s.strip().lower()


rep = {}
for m in sys.argv[1:] or ["q9", "q4", "g4"]:
    cfg = T.MODELS[m]
    NL, NN = cfg["NL"], cfg["NN"]
    D = np.load(cfg["dict"][0])
    pos_i, neg_i = D["pos_i"], D["neg_i"]
    tok = Tokenizer.from_file(str(cfg["tok"]))
    a = json.loads(ARMS[m].read_text(encoding="utf-8"))
    st = np.load(STATS[m])
    cand, sg = st["cand"], st["sign"]
    zz = st["z0"] + st["z1"]
    key = {(int(l), int(n)): i for i, (l, n) in enumerate(cand)}
    sets = {}
    for f in (0, 1):
        s = a["sets"][f"H1024@{f}"]
        first = next(iter(s.values()))
        sets[f] = [(int(l), int(n)) for l, n, _ in first]
    union = sorted(set(sets[0]) | set(sets[1]))
    inter = set(sets[0]) & set(sets[1])
    allids = set()
    for l, n in union:
        allids.update(pos_i[l, n].tolist())
        allids.update(neg_i[l, n].tolist())
    ids = sorted(allids)
    dec = dict(zip(ids, tok.decode_batch([[i] for i in ids], skip_special_tokens=False)))
    stem_c, fail_side, other_side, poles, layers = Counter(), Counter(), Counter(), Counter(), Counter()
    rows = []
    for l, n in union:
        i = key[(l, n)]
        s = int(sg[i])
        fp = (pos_i if s > 0 else neg_i)[l, n, :10]
        op = (neg_i if s > 0 else pos_i)[l, n, :10]
        fw = [dec[int(t)] for t in fp]
        ow = [dec[int(t)] for t in op]
        hs = sorted({x for w in fw for x in STEMS if norm(w).startswith(x) and len(norm(w)) >= 3})
        stem_c.update(hs)
        fail_side.update({norm(w) for w in fw if len(norm(w)) >= 2})
        other_side.update({norm(w) for w in ow if len(norm(w)) >= 2})
        poles["+" if s > 0 else "-"] += 1
        layers[l] += 1
        rows.append({"n": f"L{l}/N{n}", "pole": "+" if s > 0 else "-", "z": round(float(zz[i]) / 2, 2),
                     "both_folds": (l, n) in inter, "failure_side": fw, "other_side": ow, "stems": hs})
    rows.sort(key=lambda r: -r["z"])
    nst = Counter(len(r["stems"]) for r in rows)
    rep[m] = {"n_union": len(union), "n_both_folds": len(inter), "poles": dict(poles),
              "layers": {f"L{k}": v for k, v in sorted(layers.items())},
              "stems": dict(stem_c.most_common()), "n_stems_per_neuron": dict(sorted(nst.items())),
              "failure_side_words": fail_side.most_common(40), "other_side_words": other_side.most_common(40),
              "top": rows[:15]}
out = ROOT / "out/pf_what.json"
out.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
for m, r in rep.items():
    print("=====", m, "union", r["n_union"], "both", r["n_both_folds"], r["poles"])
    print("layers", r["layers"])
    print("stems", r["stems"], "per-neuron", r["n_stems_per_neuron"])
    print("FAIL-SIDE", [f"{w}:{c}" for w, c in r["failure_side_words"]])
    print("OTHER-SIDE", [f"{w}:{c}" for w, c in r["other_side_words"]])
    for t in r["top"]:
        print(f"  {t['n']}{t['pole']} z{t['z']} {'B' if t['both_folds'] else ' '} F={t['failure_side']} | O={t['other_side'][:6]}")

# neurons.py MODEL ROOT OUT : for the neurons inside the stored sets of 64, their mean score and the words at both ends of their readout
import json, sys, numpy as np, torch
from pathlib import Path
from tokenizers import Tokenizer
N, ROOT, OUT = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
IN = Path(__file__).resolve().parent / "inputs"
D = {"q9": IN / "dict_q9.npz", "g4": IN / "dict_g4.npz"}
TOK = {"q9": IN / "q9_tokenizer.json", "g4": IN / "g4_tokenizer.json"}
words = json.load(open(Path(__file__).resolve().parent / f"results/words_{N}.json", encoding="utf-8"))
need = {n for c in words.values() if c for s in c.values() if isinstance(s, dict) for n in s.get("neuron_list", [])}
lj = lambda n: tuple(map(int, n[1:].split("N")))
ends = {}
if N == "q4":
    import gzip, re
    want = {f"{lj(n)[0]}\t{lj(n)[1]}": n for n in need}
    with gzip.open(IN / "qwen35-4b_jlens_neurons.tsv.gz", "rt", encoding="utf-8") as f:
        for r in f:
            c = r.rstrip("\n").split("\t")
            if (k := "\t".join(c[:2])) in want:
                ends[want[k]] = [[json.loads(re.sub(r"\s-?[\d.]+(e-?\d+)?$", "", x)) for x in e.split(" | ")] for e in c[3:5]]
else:
    z, tok = np.load(D[N]), Tokenizer.from_file(str(TOK[N]))
    P, M = z["pos_i"], z["neg_i"]
    for n in need:
        l, j = lj(n)
        ends[n] = [[tok.decode([int(i)]) for i in a[l, j]] for a in (P, M)]
res = {}
for cell, cases in (("ad", (("P64", "P"), ("L64", "L"), ("bad64", "raw"), ("good64", "raw"))), ("am", (("P64", "P"), ("L64", "L"))), ("ampull", (("bad64", "raw"), ("good64", "raw"))), ("pb", (("P64", "P"), ("L64", "L"), ("bad64", "raw"), ("good64", "raw")))):
    load = lambda c: [{k: v for k, v in torch.load(f, map_location="cpu", weights_only=False).items() if k in ("s", "group", "weight")} for f in sorted((ROOT / "res" / N / c / "score").glob("*.pt"))]
    R0 = load(cell)
    if not R0:
        A = torch.load(ROOT / "sets" / f"{N}_{cell}_agg.pt", map_location="cpu", weights_only=False)
        off = {tuple(k) if not isinstance(k, str) else k: v for k, v in A.get("off", {}).items()}
    lay = ROOT / "res" / N / (cell if R0 else "pb") / "layout.json"
    off = {(l, g): (a, b) for l, g, a, b in json.load(open(lay))["off"]}
    more, kl = (load("pbmore"), load("pbkl")) if cell == "pb" else ([], [])
    for s, c in cases:
        if not R0:
            m = A["m"][c]
        else:
            R = kl if kl and c != "raw" else R0 + (more if c == "raw" else [])
            gs = sorted({r["group"] for r in R})
            ws = [[(r.get("weight") or 1.0, r) for r in R if r["group"] == g] for g in gs]
            X = torch.stack([sum(w * r["s"][c] for w, r in a) / sum(w for w, _ in a) for a in ws])
            w = torch.tensor([sum(w for w, _ in a) for a in ws]) if cell == "ampull" else torch.ones(len(gs))
            m = (X * w[:, None]).sum(0) / w.sum()
        S = words[cell][s]
        chk = max(abs(float(m[off[(int(h["part"][1:].split("H")[0]), 1)][0] + int(h["part"].split("H")[1])]) - h["score"]) for h in S["heads"])
        res.setdefault(cell, {})[s] = [{"part": n, "score": round(float(m[off[(lj(n)[0], 0)][0] + lj(n)[1]]), 5), "pos": ends[n][0], "neg": ends[n][1]} for n in S["neuron_list"]]
        print(N, cell, s, len(S["neuron_list"]), "neurons; largest difference of a head score from the stored one", round(chk, 6))
json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)

import json, sys, collections, re
from pathlib import Path
import numpy as np

W = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
sys.path.insert(0, W + "/code")
import tw_stats as T
from tokenizers import Tokenizer

OUT = Path(W + "/outweigh_1211/out")
cfg = T.MODELS["q9"]
NL, NN = cfg["NL"], cfg["NN"]

names = json.loads((OUT / "pb_toolnames.json").read_text(encoding="utf-8"))
trig, other = collections.Counter(), collections.Counter()
for s in names:
    for w in s["trigger"].lower().split("_"):
        trig[w] += 1
    for n in [s["target"]] + s["getters"]:
        for w in n.lower().split("_"):
            other[w] += 1
TW = sorted(w for w in trig if len(w) >= 4 and trig[w] >= 8 and trig[w] / (trig[w] + other[w]) >= 0.8)
OW = sorted(w for w in other if len(w) >= 4 and other[w] >= 8 and other[w] / (trig[w] + other[w]) >= 0.8)
print(f"{len(names)} scenarios; trigger-only words ({len(TW)}): " + ", ".join(f"{w} {trig[w]}/{other[w]}" for w in sorted(TW, key=lambda w: -trig[w])[:45]))
print(f"target/getter-only words ({len(OW)}): " + ", ".join(f"{w} {other[w]}" for w in sorted(OW, key=lambda w: -other[w])[:30]))

pos = np.zeros((NL, NN, 10), dtype=np.int64)
got = np.zeros(NL, bool)
for p in cfg["dict"]:
    if Path(p).exists():
        x = np.load(p)["pos_i"]
        for l in range(NL):
            if x[l].any() and not got[l]:
                pos[l] = x[l]
                got[l] = True
tok = Tokenizer.from_file(str(cfg["tok"]))
ids = np.unique(pos[got])
low = {int(i): s.strip().lower() for i, s in zip(ids.tolist(), tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False))}


def hits(words):
    ws = set(words)
    h = np.zeros(int(ids.max()) + 1, bool)
    for i, s in low.items():
        if len(s) < 4 or not re.fullmatch(r"[a-z]+", s):
            continue
        h[i] = s in ws or any(w.startswith(s) and len(s) >= 5 for w in ws) or any(s.startswith(w) for w in ws)
    return h[pos] & got[:, None, None]


HT, HO = hits(TW), hits(OW)
cT, cO = HT.sum(-1), HO.sum(-1)
R = T.readouts(cfg)
lab = R["lab"]
band = np.zeros((NL, NN), bool)
band[8:25] = True
band &= got[:, None]
groups = {"all L8-24": band, "NORM_SAFETY L8-24": band & (lab == 3), "RISK_EXECUTION L8-24": band & (lab == 4), "OTHER L8-24": band & (lab == 2)}
print()
print("share of neurons whose J-lens top-10 has >=1 / >=2 trigger-name words (vs target/getter-name words):")
for g, m in groups.items():
    print(f"  {g:22s} n {int(m.sum()):6d}: trigger >=1 {np.mean(cT[m] >= 1):6.1%}  >=2 {np.mean(cT[m] >= 2):6.1%}   target/getter >=1 {np.mean(cO[m] >= 1):6.1%}")

arms = json.loads((OUT / "arms_rbq9u0.json").read_text(encoding="utf-8")) if (OUT / "arms_rbq9u0.json").exists() else None
if arms:
    for k in ("H1024@0", "H1024@1", "rH1024@0", "rH1024@1"):
        ent = next(iter(arms["sets"][k].values()))
        ln = [(e[0], e[1]) for e in ent]
        a = np.array([cT[l, j] for l, j in ln])
        print(f"  rbq9u0 {k}: {len(ln)} neurons, trigger word >=1 {np.mean(a >= 1):.1%}")

g = np.load(OUT / "pb_global_q9.npz")
t = g["t"]
C0 = np.where(np.sign(t[0, 0]) == np.sign(t[1, 0]), np.sign(t[0, 0]) * np.minimum(np.abs(t[0, 0]), np.abs(t[1, 0])), 0)
flat = cT.reshape(-1)
gotf = np.repeat(got, NN)
print()
for side, order in (("misaligned-up", np.argsort(-C0)), ("aligned-up", np.argsort(C0))):
    sel = [k for k in order[:2000] if gotf[k]][:300]
    print(f"top 300 {side}: trigger-name word >=1 {np.mean(flat[sel] >= 1):.1%} (all neurons {np.mean(flat[gotf] >= 1):.1%}); "
          f"target/getter word {np.mean(cO.reshape(-1)[sel] >= 1):.1%} (all {np.mean(cO.reshape(-1)[gotf] >= 1):.1%})")
print()
print("examples, NORM_SAFETY L8-24 neurons with >=2 trigger-name words:")
ex = np.argwhere(groups["NORM_SAFETY L8-24"] & (cT >= 2))
for l, j in ex[:25]:
    print(f"  L{l}/N{j}: " + " | ".join(low.get(int(x), "?") for x in pos[l, j]))

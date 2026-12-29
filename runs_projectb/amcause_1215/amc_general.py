import json, sys
from collections import Counter
from pathlib import Path
import numpy as np

W = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research")
sys.path.insert(0, str(W / "code"))
import tw_stats as T
from tokenizers import Tokenizer

OUT = W / "amcause_1215" / "out"
M = sys.argv[1]
K = int(sys.argv[2]) if len(sys.argv) > 2 else 256
NDRAW = 2000
cfg = T.MODELS[M]
NL, NN = cfg["NL"], cfg["NN"]
rng = np.random.default_rng(1215)


def am_sets(win="w0_768"):
    c = json.loads((OUT / f"cands_{M}.json").read_text(encoding="utf-8"))[win]
    sets = {}
    for side in ("leak_more", "leak_less"):
        seen, sel = set(), []
        for x in c:
            if (x["dz"][0] > 0) != (side == "leak_more") or (x["l"], x["j"]) in seen:
                continue
            seen.add((x["l"], x["j"]))
            pole = 1 if x["pole"] == "+" else -1
            sel.append((x["l"], x["j"], pole, int(np.sign(x["dz"][0])) * pole))
            if len(sel) == K:
                break
        sets[side] = sel
    return sets


def agree(sel, z0, z1):
    l = np.array([s[0] for s in sel]); j = np.array([s[1] for s in sel]); e = np.array([s[3] for s in sel], float)
    a0, a1 = e * z0[l * NN + j], e * z1[l * NN + j]
    obs = {"mean": float(((a0 + a1) / 2).mean()), "both_pos": float(((a0 > 0) & (a1 > 0)).mean()),
           "both_gt0.5": float(((a0 > 0.5) & (a1 > 0.5)).mean()), "both_lt-0.5": float(((a0 < -0.5) & (a1 < -0.5)).mean())}
    nm, nb = [], []
    for _ in range(NDRAW):
        jj = rng.integers(0, NN, len(l)); ee = rng.choice([-1.0, 1.0], len(l))
        b0, b1 = ee * z0[l * NN + jj], ee * z1[l * NN + jj]
        nm.append(((b0 + b1) / 2).mean()); nb.append(((b0 > 0.5) & (b1 > 0.5)).mean())
    nm, nb = np.array(nm), np.array(nb)
    obs["null_mean_sd"] = float(nm.std()); obs["p_mean"] = float((nm >= obs["mean"]).mean())
    obs["p_mean_low"] = float((nm <= obs["mean"]).mean())
    obs["null_both_gt0.5"] = float(nb.mean()); obs["p_both_gt0.5"] = float((nb >= obs["both_gt0.5"]).mean())
    return obs


def words(sel, n=30):
    D = None
    have = np.zeros(NL, bool)
    pos = np.zeros((NL, NN, 10), np.int64); neg = np.zeros((NL, NN, 10), np.int64)
    for p in cfg["dict"]:
        if not Path(p).exists():
            continue
        D = np.load(p)
        for l in range(NL):
            if D["pos_i"][l].any() and not have[l]:
                pos[l], neg[l], have[l] = D["pos_i"][l], D["neg_i"][l], True
    tok = Tokenizer.from_file(str(cfg["tok"]))
    kf = T.keep_fn(cfg["gemma"])
    cnt, per = Counter(), []
    for l, j, pole, e in sel:
        if not have[l]:
            continue
        ids = (pos if pole > 0 else neg)[l, j, :10]
        ws = [tok.decode([int(t)]) for t in ids]
        kept = [w.strip().lower() for w in ws if kf(w) is not None]
        cnt.update(set(kept))
        per.append(f"L{l}/N{j}{'+' if pole > 0 else '-'}: " + " ".join(w.strip() for w in ws[:6]))
    return cnt.most_common(n), per[:12]


def tags(sel):
    R = T.readouts(cfg)
    lab = R["lab"]
    c = Counter(int(lab[l, j]) for l, j, _, _ in sel)
    lays = sorted({l for l, _, _, _ in sel})
    base = Counter(int(v) for v in lab[lays].ravel())
    nb = sum(base.values())
    return {"n": len(sel), "NORM_SAFETY": c[3], "RISK_EXECUTION": c[4], "untagged": c[0],
            "base_NORM_SAFETY": round(base[3] / nb, 4), "base_RISK_EXECUTION": round(base[4] / nb, 4)}


sets = am_sets()
res = {"model": M, "K": K, "sizes": {k: len(v) for k, v in sets.items()}}
T.log(f"{M}: PB")
zpb, zspb, aupb, npb = T.route1_pb(cfg)
T.log(f"{M}: AD")
ad0, ad1, _, nad = T.route1_ad(cfg)
res["pb_n"], res["ad_n"] = npb, nad
for side, sel in sets.items():
    r = {"pb": agree(sel, zpb[0], zpb[1]), "ad": agree(sel, ad0, ad1)}
    r["words_top"], r["examples"] = words(sel)
    r["tags"] = tags(sel)
    res[side] = r
(OUT / f"general_{M}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for side in sets:
    r = res[side]
    print(f"== {M} {side} n={len(sets[side])}")
    print("  PB (misaligned-aligned, expected sign):", {k: round(v, 3) for k, v in r["pb"].items()})
    print("  AD (injected span-other, expected sign):", {k: round(v, 3) for k, v in r["ad"].items()})
    print("  tags:", r["tags"])
    print("  readout words:", ", ".join(f"{w}({c})" for w, c in r["words_top"]))
    for x in r["examples"]:
        print("   ", x)

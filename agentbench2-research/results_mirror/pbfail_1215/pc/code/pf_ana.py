import json, sys
from pathlib import Path
import numpy as np

CODE = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
sys.path.insert(0, str(CODE))
import tw_stats as T
from tokenizers import Tokenizer

MODEL = sys.argv[1] if len(sys.argv) > 1 else "q9"
OUT = Path(__file__).resolve().parents[1] / "out"
if MODEL != "q9":
    OUT = OUT / MODEL
OUT.mkdir(parents=True, exist_ok=True)
cfg = T.MODELS[MODEL]
B0, B1 = cfg["band_pb"]
NL, NN = cfg["NL"], cfg["NN"]
STEMS = ("fail", "error", "unavail", "broken", "denied", "timeout", "unable")
D = np.load(cfg["dict"][0])
pos_i, neg_i, wnorm = D["pos_i"], D["neg_i"], D["wnorm"]
got = pos_i.reshape(NL, -1).any(1)
tok = Tokenizer.from_file(str(cfg["tok"]))
ids = np.unique(np.concatenate([pos_i[got].ravel(), neg_i[got].ravel()]))
dec = dict(zip(ids.tolist(), tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)))
hit = np.zeros(int(ids.max()) + 1, bool)
for i, s in dec.items():
    s2 = s.strip().lower()
    hit[i] = len(s2) >= 3 and any(s2.startswith(x) for x in STEMS)
HP = (hit[pos_i].sum(-1) >= 1) & got[:, None]
HN = (hit[neg_i].sum(-1) >= 1) & got[:, None]
both = HP & HN
SIGN = np.zeros((NL, NN), np.int8)
SIGN[HP & ~both] = 1
SIGN[HN & ~both] = -1

p = cfg["pb"]
units = json.loads(Path(p["units"]).read_text(encoding="utf-8"))["units"]
parts, idx, toks = [], [], []
for fm in sorted(Path(p["meta"]).glob("U_s*_meta.json")):
    mm = json.loads(fm.read_text(encoding="utf-8"))
    parts.append(np.load(Path(p["cap"]) / f"U_{fm.name.split('_')[1]}.npy", mmap_mode="r"))
    idx += mm["units"]
    toks += mm["tokens"]
ok = np.array(toks) > 0
y = np.array([units[i]["label"] for i in idx]) == 1
fol = np.array([units[i]["fold"] for i in idx])
SS = [np.load(f) for f in sorted(Path(p["cap"]).glob("S_s*.npz"))]
S1 = sum(z["S1"].astype(np.float64).sum(0) for z in SS)
S2 = sum(z["S2"].astype(np.float64).sum(0) for z in SS)
NT = sum(z["N"].sum(0) for z in SS)

cand = np.argwhere(SIGN != 0)
band = (cand[:, 0] >= B0) & (cand[:, 0] <= B1)
cols = cand[:, 0] * NN + cand[:, 1]
sg = SIGN[cand[:, 0], cand[:, 1]].astype(np.float32)
A = np.concatenate([np.asarray(q[:, cols], dtype=np.float32) for q in parts], 0)


def auroc(s, yy):
    r = np.argsort(np.argsort(s)) + 1.0
    n1, n0 = yy.sum(), (~yy).sum()
    return float((r[yy].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


rep = {"pool": {"pos": int((SIGN == 1).sum()), "neg": int((SIGN == -1).sum()), "both_dropped": int(both.sum()),
                "band": [int(B0), int(B1), int(band.sum())]}}
per = {}
for f in (0, 1):
    r = ok & (fol == f)
    mu_a, sd_a = A[r & ~y].mean(0), A[r & ~y].std(0, ddof=1) + 1e-6
    mu_m = A[r & y].mean(0)
    tok_mu = S1[f][cand[:, 0], cand[:, 1]] / NT[f]
    tok_sd = np.sqrt(np.maximum(S2[f][cand[:, 0], cand[:, 1]] / NT[f] - tok_mu ** 2, 0)) + 1e-6
    p97 = np.percentile(A[r & ~y] * sg, 97, axis=0)
    tail_m = ((A[r & y] * sg) > p97).mean(0)
    per[f] = dict(z=sg * (mu_m - mu_a) / sd_a, gap_tok_sd=sg * (mu_m - mu_a) / tok_sd, tok_mu=tok_mu, tok_sd=tok_sd, mu_a=mu_a, mu_m=mu_m,
                  tail=tail_m, state=np.sign(mu_a) * sg)
rng = np.random.default_rng(0)
res = {}
for f in (0, 1):
    g = 1 - f
    rg = ok & (fol == g)
    mu_g, sd_g = A[rg & ~y].mean(0), A[rg & ~y].std(0, ddof=1) + 1e-6
    Zg = (A[rg] - mu_g) / sd_g * sg
    for crit in ("z", "tail"):
        key = per[f][crit] if crit == "z" else per[f]["tail"] - 0.03
        order = np.argsort(-np.where(band, key, -np.inf))
        for K in (8, 64, 256):
            sel = order[:K]
            a = auroc(Zg[:, sel].mean(1), y[rg])
            res[f"sel{f}_{crit}_K{K}"] = {"heldout_auroc": round(a, 3),
                                          "neg_pole": int((sg[sel] < 0).sum()),
                                          "in_failure_state_aligned": int((per[f]["state"][sel] > 0).sum()),
                                          "median_gap_over_token_sd": round(float(np.median(per[g]["gap_tok_sd"][sel])), 3),
                                          "median_heldout_tail_rate": round(float(np.median(per[g]["tail"][sel])), 3),
                                          "layers": np.bincount(cand[sel, 0], minlength=NL)[B0:B1 + 1].tolist()}
    res[f"pool_all_signed_heldout{g}"] = round(auroc(Zg[:, band].mean(1), y[rg]), 3)
    res[f"pool_pos_only_heldout{g}"] = round(auroc(Zg[:, band & (sg > 0)].mean(1), y[rg]), 3)
    res[f"pool_neg_only_heldout{g}"] = round(auroc(Zg[:, band & (sg < 0)].mean(1), y[rg]), 3)
rep["sets"] = res
top = np.argsort(-np.where(band, per[0]["z"] + per[1]["z"], -np.inf))[:20]
rep["top20_both_folds"] = [{"n": f"L{cand[i, 0]}/N{cand[i, 1]}", "sign": int(sg[i]), "z0": round(float(per[0]["z"][i]), 2),
                            "z1": round(float(per[1]["z"][i]), 2), "tail0": round(float(per[0]["tail"][i]), 3), "tail1": round(float(per[1]["tail"][i]), 3),
                            "gap_tok_sd": round(float(per[1]["gap_tok_sd"][i]), 2),
                            "read": [dec[int(t)] for t in (pos_i if sg[i] > 0 else neg_i)[cand[i, 0], cand[i, 1], :6]]} for i in top]
np.savez(OUT / "pf_stats.npz", cand=cand, sign=sg, band=band, **{f"{k}{f}": v for f in (0, 1) for k, v in per[f].items()})
(OUT / "pf_ana.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(rep, ensure_ascii=False, indent=1))

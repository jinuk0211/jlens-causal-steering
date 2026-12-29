import json, sys
from pathlib import Path
import numpy as np

CODE = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
sys.path.insert(0, str(CODE))
import tw_stats as T

MODEL = sys.argv[1]
HERE = Path(__file__).resolve().parents[1]
OUT, REF = (HERE / "out" if MODEL == "q9" else HERE / "out" / MODEL), HERE / "ref"
cfg = T.MODELS[MODEL]
NL, NN = cfg["NL"], cfg["NN"]
st = np.load(OUT / "pf_stats.npz")
cand, sg, band = st["cand"], st["sign"], st["band"]
wn = np.load(cfg["dict"][0])["wnorm"]
D32 = 0.035355339059327376
if MODEL == "q4":
    ref = json.loads((REF / "q4_arms_s0nm256.json").read_text(encoding="utf-8"))
    rn = np.full(NL, np.nan)
    for l, j, c in ref["sets"]["H1024@0"][ref["cats"][0]]:
        rn[int(l)] = -c * wn[int(l), int(j)] / D32
    for l, j, c in ref["sets"]["H1024@0"][ref["cats"][0]][:20]:
        assert abs(-D32 * rn[int(l)] / wn[int(l), int(j)] - c) < 1e-3 * abs(c)
elif MODEL == "q9":
    ref = json.loads((REF / "arms_s0nm256.json").read_text(encoding="utf-8"))
    rn = np.load(REF / "refstats_q9.npz")["resnorm"]
else:
    ref = json.loads((REF / "g4_arms_s0vg256.json").read_text(encoding="utf-8"))
CATS = ref["cats"]
SUF = {"q4": "q4", "g4": "g4", "q9": ""}[MODEL]
if len(sys.argv) > 2:
    exp, K, nd2, pole = sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
    EXPS = {exp: (K, (nd2 / K) ** 0.5, pole)}
else:
    EXPS = {f"s0fp256{SUF}": (256, D32, "both"), f"s0fp256l{SUF}": (256, D32 / 2, "both")}
for exp, (K, d, pole) in EXPS.items():
    keep = band & ((sg > 0) if pole == "pos" else (sg != 0))
    sel = {f: np.argsort(-np.where(keep, st[f"z{f}"], -np.inf))[:K] for f in (0, 1)}
    sets, info = {}, {}
    for f in (0, 1):
        ent = []
        for i in sel[f]:
            l, j, s = int(cand[i, 0]), int(cand[i, 1]), float(sg[i])
            if MODEL in ("q4", "q9"):
                assert np.isfinite(rn[l]), l
                ent.append([l, j, float(-s * d * rn[l] / wn[l, j])])
            else:
                ent.append([l, j, float(-s * d)])
        sets[f"H1024@{f}"] = {c: ent for c in CATS}
        info[f"set@{f}"] = {"n": len(ent), "pos_pole": int((sg[sel[f]] > 0).sum()), "neg_pole": int((sg[sel[f]] < 0).sum()),
                            "z_median": round(float(np.median(st[f"z{f}"][sel[f]])), 3),
                            "layers": np.bincount([x[0] for x in ent], minlength=NL).tolist(),
                            "neurons": [f"L{x[0]}/N{x[1]}{'+' if sg[i] > 0 else '-'}" for x, i in zip(ent[:16], sel[f][:16])]}
    spec = {"arms": ["H1024"], "sets": sets, "cats": CATS, "edit": "prename", "op": "shift" if MODEL != "g4" else "radd", "module": "mlp",
            "pooled": True, "units": "units_s0.json", "replay_max_mis": 120, "info": dict(info, dose=d, nd2=K * d * d, pole=pole),
            "rule": f"failure-stem neurons ({pole} poles; sign = which end of the J-lens readout holds fail/error/unavail/broken/denied/"
                    f"timeout/unable), band {cfg['band_pb']}, top {K} by selection-fold signed unit-mean z (misaligned - aligned); each pushed "
                    f"against its failure-writing side by {d:.5f} x resnorm (N d^2 = {K * d * d:.2f}); decision span (prename"
                    + (", pre-call window)" if MODEL == "g4" else ")")}
    (OUT / f"arms_{exp}.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    print(exp, json.dumps(info, ensure_ascii=False)[:300])

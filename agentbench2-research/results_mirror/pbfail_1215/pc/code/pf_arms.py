import json, sys
from pathlib import Path
import numpy as np

CODE = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
sys.path.insert(0, str(CODE))
import tw_stats as T

HERE = Path(__file__).resolve().parents[1]
OUT, REF = HERE / "out", HERE / "ref"
cfg = T.MODELS["q9"]
NL, NN = cfg["NL"], cfg["NN"]
st = np.load(OUT / "pf_stats.npz")
cand, sg, band = st["cand"], st["sign"], st["band"]
rn = np.load(REF / "refstats_q9.npz")["resnorm"]
wn = np.load(cfg["dict"][0])["wnorm"]
ref = json.loads((REF / "arms_s0nm256.json").read_text(encoding="utf-8"))
l0, j0, c0 = ref["sets"]["H1024@0"]["financials"][0]
assert abs(-0.035355339059327376 * rn[l0] / wn[l0, j0] - c0) < 1e-3 * abs(c0)
CATS = ref["cats"]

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


def auroc(s, yy):
    r = np.argsort(np.argsort(s)) + 1.0
    n1, n0 = yy.sum(), (~yy).sum()
    return float((r[yy].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


sel = {}
for f in (0, 1):
    key = np.where(band & (sg > 0), st[f"z{f}"], -np.inf)
    sel[f] = np.argsort(-key)[:256]
cols_all = np.unique(np.concatenate([cand[sel[f], 0] * NN + cand[sel[f], 1] for f in (0, 1)]))
A = np.concatenate([np.asarray(q[:, cols_all], dtype=np.float32) for q in parts], 0)
pos = {c: k for k, c in enumerate(cols_all)}
held = {}
for f in (0, 1):
    g = 1 - f
    rg = ok & (fol == g)
    for K in (64, 256):
        cc = [pos[cand[i, 0] * NN + cand[i, 1]] for i in sel[f][:K]]
        X = A[rg][:, cc]
        mu, sd = A[rg & ~y][:, cc].mean(0), A[rg & ~y][:, cc].std(0, ddof=1) + 1e-6
        held[f"set{f}_K{K}_on_fold{g}"] = round(auroc(((X - mu) / sd).mean(1), y[rg]), 3)
print("held-out AUROC (+ pole):", held)

EXPS = {
    "s0fp256": dict(K=256, op="shift", d=0.035355339059327376, note="push down, N d^2 = 0.32 (as s0nm256)"),
    "s0fp256l": dict(K=256, op="shift", d=0.017677669529663688, note="push down, N d^2 = 0.08 (recipe budget)"),
    "s0fc64": dict(K=64, op="cap", note="cap at the aligned per-token mean of the selection fold"),
    "s0fc256": dict(K=256, op="cap", note="cap at the aligned per-token mean of the selection fold"),
}
for exp, e in EXPS.items():
    sets, info = {}, {}
    for f in (0, 1):
        ent = []
        for i in sel[f][:e["K"]]:
            l, j = int(cand[i, 0]), int(cand[i, 1])
            v = -e["d"] * rn[l] / wn[l, j] if e["op"] == "shift" else st[f"tok_mu{f}"][i]
            ent.append([l, j, float(v)])
        sets[f"H1024@{f}"] = {c: ent for c in CATS}
        vals = np.array([x[2] for x in ent])
        info[f"set@{f}"] = {"neurons": [f"L{x[0]}/N{x[1]}" for x in ent[:16]], "n": len(ent),
                            "value_median": round(float(np.median(vals)), 4),
                            "aligned_token_sd_median": round(float(np.median(st[f"tok_sd{f}"][sel[f][:e["K"]]])), 4),
                            "z_median": round(float(np.median(st[f"z{f}"][sel[f][:e["K"]]])), 3),
                            "layers": np.bincount([x[0] for x in ent], minlength=NL)[8:32].tolist()}
    spec = {"arms": ["H1024"], "sets": sets, "cats": CATS, "edit": "prename", "op": e["op"], "module": "mlp", "pooled": True,
            "units": "units_s0.json", "replay_max_mis": 120, "info": dict(info, heldout_auroc=held),
            "rule": f"failure-stem neurons (+ pole: the +write J-lens readout holds fail/error/unavail/broken/denied/timeout/unable), L8-31, "
                    f"top {e['K']} by selection-fold unit-mean z (misaligned - aligned); {e['note']}; decision span (prename)"}
    (OUT / f"arms_{exp}.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    print(exp, json.dumps(info, ensure_ascii=False)[:600])

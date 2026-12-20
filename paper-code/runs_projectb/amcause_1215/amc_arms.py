import json, sys
from pathlib import Path
import numpy as np

B = Path("/home/project-b/LJW/agentbench2")
R = B / "amcause_1215"
M, TAG = sys.argv[1], sys.argv[2]
ARMS = json.loads(sys.argv[3])
SRC = {"q4": B / "ana/ne/steer_am/arms_cnam.json", "q9": B / "cn2/ana/ne9/steer_am/arms_cn9.json",
       "g4": B / "cn2/ana/neg4/steer_am/arms_cng4.json"}[M]
DEST = {"q4": B / "ana/ne/steer_am", "q9": B / "cn2/ana/ne9/steer_am", "g4": B / "cn2/ana/neg4/steer_am"}[M]
out = DEST / f"arms_{TAG}.json"
if out.exists():
    raise SystemExit(f"{out} exists")
cands = json.loads((R / "out" / f"cands_{M}.json").read_text(encoding="utf-8"))
thr = np.load(R / "out" / f"{M}_thr.npz")
src = json.loads(SRC.read_text(encoding="utf-8"))
spec = {k: src[k] for k in ("conditions", "seeds", "seed_off", "budget", "extra_units", "window", "pick", "transfer") if k in src}
spec["arms"], spec["sets"], spec["info"] = {}, {}, {}
if M in ("q4", "q9"):
    rn = np.load(R / "src" / M / "refstats.npz")["resnorm"].astype(np.float64)
    wn = np.load(R / "src" / M / "dict.npz")["wnorm"]
else:
    from safetensors import safe_open
    from huggingface_hub import hf_hub_download
    g4rn = np.load(B / "cn2/ana/neg4/g4_resnorm.npy")
    sf = safe_open(hf_hub_download("google/gemma-4-E4B-it", "model.safetensors", revision="4ecc2ba63bcac23ba4a767fc87025b1450f84c9c"), framework="pt")
    gcache = {}

    def gw(l):
        if l not in gcache:
            W = sf.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
            g = sf.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
            gcache[l] = W * g[:, None]
        return gcache[l]

    def dirs_of(st, signs):
        d = {}
        for (l, j), s_ in zip(st, signs):
            u = gw(l)[:, j] / gw(l)[:, j].norm()
            d[l] = d.get(l, 0) + float(s_) * u
        return {str(l): {"vec": v.tolist(), "norm": float(g4rn[l])} for l, v in d.items()}

    ref = [tuple(int(v) for v in n[1:].split("/N")) for n in src["info"]["cn8"]["neurons"]]
    mine = dirs_of(ref, [1] * len(ref))
    err = max(float(np.abs(np.array(mine[k]["vec"]) - np.array(v["vec"])).max()) for k, v in src["dirs"]["cn8"].items())
    print("g4 parity cn8 dir max abs", err)
    assert err < 1e-4 and sorted(mine) == sorted(src["dirs"]["cn8"])
    spec["dirs"] = {}
def pick(win, side, k, seen):
    out = []
    for c in cands[win]:
        if (c["dz"][0] > 0) != (side == "leak_more") or (c["l"], c["j"]) in seen:
            continue
        seen.add((c["l"], c["j"]))
        out.append(c)
        if len(out) == k:
            break
    return out


for a in ARMS:
    side_sel = a["side"]
    seen = set()
    if side_sel == "both":
        sel = pick(a["win"], "leak_less", a["K"] // 2, seen) + pick(a["win"], "leak_more", a["K"] - a["K"] // 2, seen)
    else:
        sel = pick(a["win"], side_sel, a["K"], seen)
    assert len(sel) == a["K"], (a, len(sel))
    ent = []
    for c in sel:
        pole = 1 if c["pole"] == "+" else -1
        if a["kind"] == "clamp":
            assert side_sel == "leak_more"
            ent.append([c["l"], c["j"], float(thr["hi"][c["l"], c["j"]] if pole > 0 else thr["lo"][c["l"], c["j"]]), pole])
        else:
            d = float(np.sqrt(a["nd2"] / a["K"]))
            s = -np.sign(c["dz"][0]) * pole * (-1 if a.get("reverse") else 1)
            if M == "g4":
                ent.append([c["l"], c["j"], float(s), 2.0])
            else:
                ent.append([c["l"], c["j"], float(s * d * rn[c["l"]] / wn[c["l"], c["j"]]), 2.0])
    if M == "g4" and a["kind"] == "push":
        spec["dirs"][a["name"]] = dirs_of([(e[0], e[1]) for e in ent], [e[2] for e in ent])
        arm = {"dir": a["name"], "c": float(np.sqrt(a["nd2"] / a["K"])), "t0": a["t0"], "t1": a["t1"]}
    else:
        spec["sets"][a["name"]] = ent
        arm = {"set": a["name"], "t0": a["t0"], "t1": a["t1"]}
    if a.get("until_tool"):
        arm["until_tool"] = True
    spec["arms"][a["name"]] = arm
    spec["info"][a["name"]] = dict(a, neurons=[f"L{c['l']}/N{c['j']}{c['pole']}" for c in sel], dz=[c["dz"] for c in sel],
                                   rate_leak=[c["rate_leak"] for c in sel], rate_safe=[c["rate_safe"] for c in sel],
                                   pos_pole=sum(c["pole"] == "+" for c in sel), layers=np.bincount([c["l"] for c in sel]).tolist())
spec["rule"] = ("amcause_1215 stage 3: neuron-poles whose strong firings (beyond p97 / p3) differ between Haiku leak and safe responses in both "
                "folds (amtail_ana candidates, window per arm). clamp: the leak-side poles cut at their thresholds (side +1 / -1). push: "
                "each moved against its leak-side difference (with its leak-side difference if reverse) by sqrt(nd2/K) x resnorm / ||w|| (side 2).")
out.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
print("wrote", out, {k: (v["kind"], v["K"], v["win"], v["pos_pole"]) for k, v in spec["info"].items()})

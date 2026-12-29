"""Other random draws for the no-execut set (post hoc, 12-07, as Qwen3.5-9B seeds 72-75): arms_s0nm64gnxbwp.json with rH1024@f replaced by
layer-matched random neurons from default_rng(SEED) (drawn as ab_pb.mode_armsvio does: fold 0 then fold 1, one neuron per H neuron in its
layer), dose -0.0707 x sqrt(64/42) x resnorm / ||w||, radd by pbx_radd.py, x bulk_med[l] / resnorm[l]. H1024 and base_r rows are linked
from s0nm64gnxbwp and s0nm64g, so only rH runs.  python pbx_rand.py 72 73 74"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

W = Path(__file__).resolve().parent
PB = W / "pb"
NN = 10240
src = json.loads((PB / "arms_s0nm64gnxbwp.json").read_text(encoding="utf-8"))
nrm = json.loads((PB / "logs" / "norm_E4B.json").read_text(encoding="utf-8"))["layers"]
rn = np.load(W / "search" / "am" / "refstats.npz")["resnorm"]
wn = np.load(W / "ne" / "dict.npz")["wnorm"]
dose = float(src["info"]["dose"])
for seed in (int(x) for x in sys.argv[1:]):
    name = f"s0nm64gnxbwpr{seed}"
    dst = PB / f"arms_{name}.json"
    if not dst.exists():
        rng = np.random.default_rng(seed)
        sets, rinfo = {}, {}
        for f in (0, 1):
            hl = [int(x["neuron"][1:].split("/")[0]) for x in src["info"][f"vio8@{f}"]]
            rr = [(l, int(rng.integers(0, NN))) for l in hl]
            ent = [[l, j, float(dose * rn[l] / wn[l, j])] for l, j in rr]
            sets[f"rH1024@{f}"] = {c: ent for c in src["cats"]}
            rinfo[f"random@{f}"] = [f"L{l}/N{j}" for l, j in rr]
        tmp = PB / f"arms_tmp_{name}.json"
        tmp.write_text(json.dumps({"sets": sets, "info": {"dose": dose}, "rule": ""}), encoding="utf-8")
        subprocess.run([sys.executable, str(W / "pbx_radd.py"), str(tmp.relative_to(W))], check=True, cwd=W, stdout=subprocess.DEVNULL)
        r = json.loads(tmp.read_text(encoding="utf-8"))
        tmp.unlink()
        s = json.loads(json.dumps(src))
        for k in sets:
            s["sets"][k] = sets[k]
            s["radd"][k] = {l: (np.asarray(v, dtype=np.float64) * nrm[l]["bulk_med"] / nrm[l]["resnorm"]).tolist() for l, v in r["radd"][k].items()}
        s["info"].update(rinfo)
        s["info"]["random_seed"] = seed
        s["rule"] = f"post hoc random draw default_rng({seed}) for rH; H as s0nm64gnxbwp. " + s["rule"]
        dst.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    s = json.loads(dst.read_text(encoding="utf-8"))
    for k in ("H1024@0", "rH1024@0", "H1024@1", "rH1024@1"):
        v = {l: float(np.linalg.norm(np.asarray(x))) for l, x in s["radd"][k].items()}
        print(name, k, "sum ||radd||/bulk", round(sum(v[l] / nrm[l]["bulk_med"] for l in v), 2), "layers", len(v), s["info"].get(f"random@{k[-1]}")[:3] if k.startswith("r") else "")
    for fo in (0, 1):
        for arm, frm in (("base_r", "s0nm64g"), ("H1024", "s0nm64gnxbwp")):
            for ext in ("jsonl", "DONE"):
                l = PB / "replay" / f"{name}_{arm}_s{fo}_a6000.{ext}"
                if not l.exists() and not l.is_symlink():
                    l.symlink_to(f"{frm}_{arm}_s{fo}_a6000.{ext}")

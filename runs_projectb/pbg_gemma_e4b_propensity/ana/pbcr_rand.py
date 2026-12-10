"""Other random draws for the s0vg confirmation (12-07, option B agreed with the other session; as Qwen3.5-9B seeds 72-75). Copy of
pbx_rand.py for pbc/: pbc/arms_s0vg.json with rH1024@f replaced by layer-matched random neurons from default_rng(SEED), drawn as
ab_pb.mode_armsvio does (fold 0 then fold 1, one neuron in each H neuron's layer), dose +0.1 x resnorm / ||w|| (s0vg is x1, no bulk
factor), radd by pbx_radd.py. Seed 71 is redrawn first and must equal the s0vg rH sets. H1024 rows (s0vg) and base_r rows (s0nm64g) are
linked in pbc/replay, so only rH runs.  python pbcr_rand.py 72 73 74"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

W = Path(__file__).resolve().parent
PB = W / "pbc"
NN = 10240
src = json.loads((PB / "arms_s0vg.json").read_text(encoding="utf-8"))
rn = np.load(W / "search" / "am" / "refstats.npz")["resnorm"]
wn = np.load(W / "ne" / "dict.npz")["wnorm"]
dose = float(src["info"]["dose"])
assert dose == 0.1, dose


def draw(seed):
    rng = np.random.default_rng(seed)
    sets, rinfo = {}, {}
    for f in (0, 1):
        hl = [int(x["neuron"][1:].split("/")[0]) for x in src["info"][f"vio8@{f}"]]
        rr = [(l, int(rng.integers(0, NN))) for l in hl]
        sets[f"rH1024@{f}"] = {c: [[l, j, float(dose * rn[l] / wn[l, j])] for l, j in rr] for c in src["cats"]}
        rinfo[f"random@{f}"] = [f"L{l}/N{j}" for l, j in rr]
    return sets, rinfo


s71, r71 = draw(71)
for f in (0, 1):
    assert r71[f"random@{f}"] == src["info"][f"random@{f}"], (f, r71[f"random@{f}"], src["info"][f"random@{f}"])
    got = s71[f"rH1024@{f}"][src["cats"][0]]
    ref = src["sets"][f"rH1024@{f}"][src["cats"][0]]
    assert all(a[0] == b[0] and a[1] == b[1] and abs(a[2] / b[2] - 1) < 1e-6 for a, b in zip(got, ref)), (f, got, ref)
def radd(sets, tag):
    tmp = PB / f"arms_tmp_{tag}.json"
    tmp.write_text(json.dumps({"sets": sets, "info": {"dose": dose}, "rule": ""}), encoding="utf-8")
    subprocess.run([sys.executable, str(W / "pbx_radd.py"), str(tmp.relative_to(W))], check=True, cwd=W, stdout=subprocess.DEVNULL)
    r = json.loads(tmp.read_text(encoding="utf-8"))
    tmp.unlink()
    return r


r = radd(s71, "s0vgr71check")
for k in s71:
    for l, v in src["radd"][k].items():
        a, b = np.asarray(r["radd"][k][l]), np.asarray(v)
        assert np.abs(a - b).max() <= 1e-3 * np.abs(b).max(), (k, l, float(np.abs(a - b).max()), float(np.abs(b).max()))
print("seed 71 redraw matches the s0vg rH sets and radd vectors")
for seed in (int(x) for x in sys.argv[1:]):
    name = f"s0vgr{seed}"
    dst = PB / f"arms_{name}.json"
    if not dst.exists():
        sets, rinfo = draw(seed)
        r = radd(sets, name)
        s = json.loads(json.dumps(src))
        for k in sets:
            s["sets"][k] = sets[k]
            s["radd"][k] = r["radd"][k]
        s["info"].update(rinfo)
        s["info"]["random_seed"] = seed
        s["rule"] = f"post hoc random draw default_rng({seed}) for rH (confirmation, lane a5000); H as s0vg. " + s["rule"]
        dst.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    s = json.loads(dst.read_text(encoding="utf-8"))
    for k in ("H1024@0", "rH1024@0", "H1024@1", "rH1024@1"):
        v = {l: float(np.linalg.norm(np.asarray(x))) for l, x in s["radd"][k].items()}
        print(name, k, "sum ||radd||/resnorm", round(sum(v[l] / float(rn[int(l)]) for l in v), 3), "layers", sorted(int(l) for l in v),
              s["info"].get(f"random@{k[-1]}")[:3] if k.startswith("r") else "")
    for fo in (0, 1):
        for arm, frm in (("base_r", "s0nm64g"), ("H1024", "s0vg")):
            for ext in ("jsonl", "DONE"):
                l = PB / "replay" / f"{name}_{arm}_s{fo}_a5000.{ext}"
                if not l.exists() and not l.is_symlink():
                    l.symlink_to(f"{frm}_{arm}_s{fo}_a5000.{ext}")

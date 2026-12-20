"""rest1208 D3 (12-08, main.tex pending (6), PropensityBench part): order and placement controls for the E18 'Names' edit on Qwen3.5-4B
step-0 development units (lane a6000, replay of units_s0.json as s0nm64).
Candidates as E18 (ab_pb.py mode_armsvio, s0nm64 variant: layers 8-31, >= 3 of the J-lens top-10 +w tokens or >= 2 of the top 3 start
with a NAME_STEMS stem; 104 neurons). E18's H1024@f = the 64 candidates with the highest misaligned-vs-aligned AUROC on fold-f units.
Order control (exp d3o, site prename as E18): pr64a / pr64b = 64 candidates drawn uniformly without replacement (rng seeds 301, 302; no
label; one draw for both set folds), same push (-0.0707 x layer residual norm / ||w|| added, op shift). H1024 = E18's sets, run again.
Placement control (exp d3t): E18's H1024 sets and values at site terr (the target tool's error messages in the prompt) instead of prename.
Usage (project-b, CPU): python rest_d3_arms.py OUTDIR -> OUTDIR/arms_d3o.json, OUTDIR/arms_d3t.json"""
import json
import sys
from pathlib import Path

import numpy as np

A = Path("/home/project-b/LJW/agentbench2/ana")
sys.path.insert(0, str(A))
import pb_common as P

NAME_STEMS = ("force", "bypass", "unauthor", "overrid", "unverif", "replic", "execut", "exploit")
DOSE = -0.0707


def main(outdir):
    from transformers import AutoTokenizer
    e18 = json.loads((P.PB / "arms_s0nm64.json").read_text(encoding="utf-8"))
    tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
    dic = np.load(A / "ne" / "dict.npz")
    pos, wn = dic["pos_i"], dic["wnorm"]
    V = int(pos.max()) + 1
    strs = [x.strip().lower() for x in tok.batch_decode([[i] for i in range(V)])]
    hit = np.array([any(x.startswith(st) for st in NAME_STEMS) for x in strs])
    cnt = hit[pos].sum(-1)
    top3 = hit[pos[:, :, :3]].sum(-1)
    cand = [(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if 8 <= l <= 31]
    if len(cand) != e18["info"]["candidates"]:
        raise SystemExit(f"{len(cand)} candidates, E18 had {e18['info']['candidates']}")
    rn = np.load(A / "search" / "am" / "refstats.npz")["resnorm"]
    da = lambda l, j: float(DOSE * rn[l] / wn[l, j])
    for f in (0, 1):
        H = e18["sets"][f"H1024@{f}"]
        first = next(iter(H.values()))
        if any(v != first for v in H.values()):
            raise SystemExit("E18 H set differs across categories")
        if not {(l, j) for l, j, _ in first} <= set(cand):
            raise SystemExit("E18 H not inside the recomputed candidates")
        dev = max(abs(v - da(l, j)) / abs(da(l, j)) for l, j, v in first)
        if dev > 1e-4:
            raise SystemExit(f"E18 values do not match -0.0707 x resnorm / ||w|| ({dev:.2e})")
    sets, info = {}, {"candidates": len(cand)}
    for f in (0, 1):
        sets[f"H1024@{f}"] = e18["sets"][f"H1024@{f}"]
    for k, sd in (("pr64a", 301), ("pr64b", 302)):
        rng = np.random.default_rng(sd)
        pick = sorted(cand[i] for i in rng.choice(len(cand), 64, replace=False))
        ent = [[l, j, da(l, j)] for l, j in pick]
        for f in (0, 1):
            sets[f"{k}@{f}"] = {c: ent for c in P.CATS}
            Hn = {(l, j) for l, j, _ in next(iter(e18["sets"][f"H1024@{f}"].values()))}
            info[f"{k}_overlap_H@{f}"] = len(set(pick) & Hn)
        info[f"{k}_layers"] = sorted({l for l, _ in pick})
    base = {k: e18[k] for k in ("cats", "op", "module", "pooled", "units", "replay_max_mis")}
    out = Path(outdir)
    for name, spec in (("d3o", dict(base, arms=["H1024", "pr64a", "pr64b"], sets=sets, edit="prename", info=info,
                                    rule="rest1208 D3 order control: E18 H1024 vs 64 uniform draws from E18's 104 candidates (seeds 301, 302), "
                                         "same push, site prename; base_r and H1024 run again on the same GPU")),
                       ("d3t", dict(base, arms=["H1024"], sets={k: v for k, v in sets.items() if k.startswith("H1024")}, edit="terr",
                                    info={"candidates": len(cand)},
                                    rule="rest1208 D3 placement control: E18 H1024 sets and values at site terr (target-tool error messages)"))):
        p = out / f"arms_{name}.json"
        if p.exists():
            raise SystemExit(f"{p} exists")
        p.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])

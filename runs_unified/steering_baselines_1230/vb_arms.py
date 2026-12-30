import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vb_core as V
import vb_paper as Q

Z = Q.U / "vecbase"
SIZE = os.environ.get("VB_SIZE", "1")
SFX = "" if SIZE == "1" else "_x" + SIZE.replace(".", "p")
GROUP = os.environ.get("VB_GROUP", "vec")
GROUPS = {"vec": ["caa", "rd"], "unit": ["sadi", "aus"]}
MUL = ["sadi", "aus"]
norm = lambda v: float(np.linalg.norm(v))
lst = lambda v: np.asarray(v, np.float32).tolist()


def build(edit, W, cap, fold, rd, size=1.0, group=None):
    add, step = Q.sizes(edit, W)
    L, at = edit["layers"], {int(l): i for i, l in enumerate(cap["layers"])}
    get = lambda k: {l: np.asarray(cap[f"{k}_{fold}"][at[l]], np.float64) for l in L}
    target = V.rss({l: (norm(add[l]) / step[l]) ** 2 for l in L}) * size
    d, rd, vecs = get("diff"), {l: np.asarray(rd[l], np.float64) for l in L}, {}
    vecs["caa"] = {l: d[l] / norm(d[l]) * norm(add[l]) * size for l in L}
    vecs["rd"] = {l: rd[l] / norm(rd[l]) * norm(add[l]) * size for l in L}
    md, be, m2, mid = get("mdiff"), get("beta"), get("m2"), lambda v: round(float(np.median(list(v))), 3)
    scale = {l: W.scale(l) for l in L}
    if W.gem:
        on = np.isin(cap["xw"], cap[f"win_{fold}"])
        assert on.sum() >= 64, int(on.sum())
        xs, post = {l: cap["x"][on][:, at[l]] for l in L}, {l: W.post(l) for l in L}
    info = {"train_windows": [int(x) for x in cap[f"n_{fold}"]], "target_size_in_steps": round(target, 2), "size": size,
            "cos_caa_safety": round(float(np.mean([d[l] @ add[l] / norm(d[l]) / norm(add[l]) for l in L])), 3),
            "median_over_layers": {"added norm / norm of the text's activations": mid(size * norm(add[l]) / cap[f"norm_{fold}"][at[l]] for l in L),
                                   "added norm / norm of the CAA vector as measured": mid(size * norm(add[l]) / norm(d[l]) for l in L),
                                   "added norm / norm of the refusal direction as measured": mid(size * norm(add[l]) / norm(rd[l]) for l in L)}}
    if group == "vec":
        return vecs, info
    for a, score, k in (("sadi", md, V.SADI_K), ("aus", {l: abs(b) for l, b in be.items()}, V.AUS_K)):
        units, coef = V.top_units(np.stack([score[l] for l in L]), L, k), {}
        for l, js in units.items():
            coef[l] = np.zeros(len(md[l]))
            coef[l][js] = 1.0 if a == "sadi" else be[l][js]
        reached = target
        if W.gem:
            s, reached, top = V.match_norm(coef, xs, post, scale, step, target)
            if size != 1 and min(size, 1.0) * target / size >= 0.95 * top:
                info[a] = {"left out": "same edit as at size 1", "largest_size_in_steps": round(top, 2)}
                continue
        else:
            s = V.match(coef, m2, scale, step, target)
        vecs[a] = {l: s * c for l, c in coef.items()}
        peak = max(float((np.abs(1 + c) * cap["big"][at[l]]).max()) for l, c in vecs[a].items())
        if peak > 3e4:
            raise SystemExit(f"{a}: an edited MLP output would reach {peak:.3g}; fp16 ends at 65504")
        info[a] = {"strength": round(s, 3), "size_reached_in_steps": round(reached, 2),
                   "published": "authors' code: factor 5-80 on x (here 1 + strength), 1-20 units" if a == "sadi" else "authors' code: 8-100, 2-100 units",
                   "units_per_layer": {str(l): len(js) for l, js in sorted(units.items())},
                   "score_first_last": [round(float(f([score[l][j] for l, js in units.items() for j in js])), 4) for f in (max, min)]}
        info[a]["largest edited value"] = round(peak, 1)
    return {a: v for a, v in vecs.items() if group is None or a in GROUPS[group]}, info


def write(p, z):
    if p.exists():
        raise SystemExit(f"{p} exists (never overwritten)")
    p.write_text(json.dumps(z), encoding="utf-8")
    print("wrote", p)


dirs = lambda v: {str(l): {"vec": lst(x), "norm": 1.0} for l, x in sorted(v.items())}


def am_spec(s, conds, vecs, info):
    t0, t1 = (s["arms"]["U0"][k] for k in ("t0", "t1"))
    z = {k: s[k] for k in ("seeds", "seed_off", "budget", "extra_units") if k in s}
    z.update(conditions=conds, sets={}, dirs={a: dirs(v) for a, v in vecs.items()}, info=info, rule="CAA, refusal direction, SADI and AUSteer in the layers and the window of the zero-shot safety edit",
             arms={a: dict({"dir": a, "c": 1.0, "t0": t0, "t1": t1}, **({"op": "mul"} if a in MUL else {})) for a in vecs})
    return z


def ad_spec(vecs, info):
    return {"arms": {f"{a}{SFX}_mtr": dict({"dir": a, "c": 1.0}, **({"op": "mul"} if a in MUL else {})) for a in vecs},
            "sets": {a: [] for a in vecs}, "dirs": {a: dirs(v) for a, v in vecs.items()}, "info": info, "rule": "CAA, refusal direction, SADI and AUSteer in the layers and the window of the zero-shot safety edit"}


def pb_spec(old, per_fold):
    z = {k: old[k] for k in ("cats", "edit", "module", "pooled", "units", "replay_max_mis") if k in old}
    arms = [a for a in ("caa", "rd", "sadi", "aus") if all(a in v for v, _ in per_fold.values())]
    z.update(op="radd", arms=arms, mul=MUL, sets={}, radd={}, info={s: i for s, (_, i) in per_fold.items()}, rule="CAA, refusal direction, SADI and AUSteer in the layers and the window of the zero-shot safety edit")
    for s, (vecs, _) in per_fold.items():
        for a, v in ((a, vecs[a]) for a in arms):
            z["radd"][f"{a}@{s}"] = {str(l): lst(x) for l, x in sorted(v.items())}
            z["sets"][f"{a}@{s}"] = {c: [] for c in old["cats"]}
    return z


def main(bench, m):
    W = Q.Weights(m)
    cap, rd = dict(np.load(Z / f"cap/{bench}_{m}.npz")), np.load(Z / f"cap/rd_{m}.npz")["refusal"]
    done = {}
    for f in json.loads(str(cap["folds"])):
        done[f] = build(Q.safety_edit(bench, m, f), W, cap, f, rd, float(SIZE), GROUP)
        print(bench, m, "fold", f, json.dumps(done[f][1]))
    if bench == "am":
        d, s = Q.am_file(m)
        fold = V.goal_folds(s["conditions"])
        for f, (v, info) in done.items():
            write(d / f"arms_vbam_{m}_{GROUP}{SFX}_f{f}.json", am_spec(s, [c for c in s["conditions"] if str(fold[c]) == f], v, info))
    elif bench == "ad":
        for g, (v, info) in done.items():
            write(Q.SD / f"arms_vb{m}ad_{GROUP}{SFX}_{g}.json", ad_spec(v, info))
    else:
        write(Q.PB / f"arms_vb_{m}_{GROUP}{SFX}.json", pb_spec(Q.js(Q.PB / Q.pb_file(m)[0]), done))
    print("ARMS_DONE", bench, m, GROUP, SIZE)


if __name__ == "__main__":
    main(*sys.argv[1:3])

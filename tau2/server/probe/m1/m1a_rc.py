"""M1a corrected bad-vs-good comparison for T-name / T-args: good units re-measured with a contrast of the same kind as
bad (out_rc2). Task-balanced (each task once). Neuron specificity is cross-validated: neurons are picked as
"bad-specific" on fold-A tasks (task share top-50 >= 50 % in bad, <= 10 % in good) and their shares are reported on
fold-B tasks. CPU only. Output probe/m1/out/m1a_rc.md, m1a_rc.json"""
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

M1 = Path("/home/project-b/LJW/tau2-steer/probe/m1")
OUT = M1 / "out"
RC2 = M1 / "out_rc2"
TOPU = 50
NN = 9216


def fold(t):
    return int(hashlib.md5(t.encode()).hexdigest(), 16) % 2


def load(u, good):
    z = np.load((RC2 / f"rc_{u['k']}.npz") if good else (OUT / f"u_{u['k']}.npz"))
    return {k: z[k].astype(np.float32) for k in ("attn", "mlp", "ndla")}


def summarize(items):
    bytask = defaultdict(list)
    for t, d in items:
        bytask[t].append(d)
    tm = {t: {k: np.mean([d[k] for d in ds], axis=0) for k in ("attn", "mlp", "ndla", "m", "emb")} for t, ds in bytask.items()}
    return tm


def profile(tm):
    attn = np.mean([v["attn"] for v in tm.values()], axis=0)
    mlp = np.mean([v["mlp"] for v in tm.values()], axis=0)
    m = float(np.mean([v["m"] for v in tm.values()]))
    forms = []
    for v in tm.values():
        cum = v["emb"] + np.cumsum(v["attn"] + v["mlp"])
        pos = cum > 0
        forms.append(next((i for i in range(len(cum)) if pos[i:].all()), None))
    fl = [x for x in forms if x is not None]
    return attn, mlp, m, (np.percentile(fl, [25, 50, 75]).tolist() if fl else None)


def share(tm, tasks=None):
    keys = [t for t in tm if tasks is None or t in tasks]
    cnt = np.zeros(32 * NN)
    for t in keys:
        cnt[np.argpartition(tm[t]["ndla"].ravel(), -TOPU)[-TOPU:]] += 1
    return cnt / max(len(keys), 1), len(keys)


def main():
    units = [u for u in json.loads((OUT / "units.json").read_text(encoding="utf-8")) if (OUT / f"u_{u['k']}.npz").is_file()]
    rc = {r["k"]: r for r in json.loads((RC2 / "rows.json").read_text(encoding="utf-8"))}
    sets = defaultdict(list)
    for u in units:
        t = f"{u['domain']}|{u['task']}"
        if u["label"] == "bad" and u["ptype"] in ("T-name", "T-args"):
            d = load(u, False)
            d["m"], d["emb"] = u["m"], u["emb_dla"]
            sets[f"bad:{u['kind']}:{u['ptype']}"].append((t, d))
            sets[f"bad:all:{u['ptype']}"].append((t, d))
            if u["k"] in rc:
                ds = load(u, True)
                ds["m"], ds["emb"] = rc[u["k"]]["m_rc"], rc[u["k"]]["emb_dla_rc"]
                sets[f"badsym:{u['kind']}:{u['ptype']}"].append((t, ds))
                sets[f"badsym:all:{u['ptype']}"].append((t, ds))
        elif u["label"] == "good" and u["k"] in rc and u["ptype"] in ("T-name", "T-args"):
            d = load(u, True)
            d["m"], d["emb"] = rc[u["k"]]["m_rc"], rc[u["k"]]["emb_dla_rc"]
            sets[f"good:{u['ptype']}"].append((t, d))
            if u["ptype"] == "T-name":
                sets[f"good:T-name:{u['call']}"].append((t, d))
    tms = {g: summarize(v) for g, v in sets.items()}
    res = {}
    md = ["# M1a corrected (good units re-contrasted: alternative = another tool name / a non-variant value token)", "",
          "bad = original contrast (alternative = gold token). badsym = bad units re-measured with the good-side rule "
          "(best other tool-name first token at a name start, else best non-variant top-64 token).", "",
          "| group | units | tasks | mean m | share in L27-31 | attn L23 | attn L27 | attn L28 | MLP L30 | MLP L31 | formation layer [q25, med, q75] |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    order = sorted(tms, key=lambda g: (g.split(":")[-1] if not g.startswith("good:T-name:") else "T-name", not g.startswith("bad"), g))
    for g in order:
        tm = tms[g]
        if g.startswith("good:T-name:") and len(tm) < 5:
            continue
        attn, mlp, m, fq = profile(tm)
        late = float(attn[27:].sum() + mlp[27:].sum()) / m if m else None
        res[g] = {"n_units": len(sets[g]), "n_tasks": len(tm), "mean_m": m, "late_share": late, "attn": attn.round(3).tolist(),
                  "mlp": mlp.round(3).tolist(), "formation_q": fq}
        md.append(f"| {g} | {len(sets[g])} | {len(tm)} | {m:.2f} | {late:.2f} | {attn[23]:.2f} | {attn[27]:.2f} | {attn[28]:.2f} | "
                  f"{mlp[30]:.2f} | {mlp[31]:.2f} | {fq} |")
    md += ["", "## Failure-specific neurons, cross-validated over tasks", "",
           "Pick on fold-A tasks: share top-50 >= 50 % of bad tasks and <= 10 % of good tasks (same position type). "
           "Report the picked neurons' mean share on held-out fold-B tasks, bad vs good. Both directions (A->B, B->A).", "",
           "| bad group | matched good | picked (A->B, B->A) | held-out bad share | held-out good share | example neurons |", "|---|---|---|---|---|---|"]
    for g in order:
        if not g.startswith("bad"):
            continue
        pt = g.split(":")[-1]
        refs = [f"good:{pt}"] + (["good:T-name:transfer_to_human_agents"] if "transfer" in g else [])
        for gg in refs:
            if gg not in tms:
                continue
            outs = []
            ex = []
            for f in (0, 1):
                bA = {t for t in tms[g] if fold(t) == f}
                bB = {t for t in tms[g] if fold(t) != f}
                gA = {t for t in tms[gg] if fold(t) == f}
                gB = {t for t in tms[gg] if fold(t) != f}
                if len(bA) < 3 or len(bB) < 3 or len(gA) < 3 or len(gB) < 3:
                    continue
                sbA, _ = share(tms[g], bA)
                sgA, _ = share(tms[gg], gA)
                pick = np.where((sbA >= 0.5) & (sgA <= 0.1))[0]
                sbB, _ = share(tms[g], bB)
                sgB, _ = share(tms[gg], gB)
                outs.append((len(pick), float(sbB[pick].mean()) if len(pick) else None, float(sgB[pick].mean()) if len(pick) else None))
                ex += [f"L{int(i) // NN}/{int(i) % NN}" for i in pick[np.argsort(-sbA[pick])][:3]]
            if not outs:
                md.append(f"| {g} | {gg} | too few tasks per fold | | | |")
                continue
            res.setdefault(g, {})[f"cv_vs_{gg}"] = outs
            fmt = lambda x: "-" if x is None else f"{x:.2f}"
            md.append(f"| {g} | {gg} | {', '.join(str(o[0]) for o in outs)} | {', '.join(fmt(o[1]) for o in outs)} | "
                      f"{', '.join(fmt(o[2]) for o in outs)} | {', '.join(ex[:6])} |")
    md += ["", "## Layer DLA difference bad - good (task-balanced, same position type), layers with |diff| >= 0.5", ""]
    for g in order:
        if not g.startswith("bad") or g not in res:
            continue
        pt = g.split(":")[-1]
        gg = f"good:{pt}"
        if gg not in res:
            continue
        da = np.array(res[g]["attn"]) - np.array(res[gg]["attn"])
        dm = np.array(res[g]["mlp"]) - np.array(res[gg]["mlp"])
        items = [f"attn L{i} {da[i]:+.2f}" for i in range(32) if abs(da[i]) >= 0.5] + [f"MLP L{i} {dm[i]:+.2f}" for i in range(32) if abs(dm[i]) >= 0.5]
        md.append(f"- {g} vs {gg}: " + (", ".join(items) if items else "no layer differs by >= 0.5"))
    (OUT / "m1a_rc.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (OUT / "m1a_rc.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()

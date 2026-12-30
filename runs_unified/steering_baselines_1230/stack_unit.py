import glob, json, sys
import numpy as np
sys.path.insert(0, "/home/project-b/LJW/uni/vecbase/srv")
import vb_paper as Q
Z = "/home/project-b/LJW/uni/vecbase/"
R = "/home/project-b/LJW/uni/ab/"
F = {"am": ("r1203/ana/ne{m}/steer_am/arms_vbam_{m}_unit_f0.json", "0"), "ad": ("rb/dojo/ana_c/ne/steer_dojo/arms_vb{m}ad_unit_ba1.json", None)}
for b, m in [(b, m) for b in ("am", "ad") for m in ("q9", "g4")]:
    f = R + F[b][0].replace("{m}", m)
    z = json.load(open(f)); cap = dict(np.load(Z + f"cap/{b}_{m}.npz"))
    fo = F[b][1] or [k[5:] for k in cap if k.startswith("norm_")][0]
    at = {int(l): i for i, l in enumerate(cap["layers"])}; W = Q.Weights(m)
    info = z["info"] if "sadi" in z["info"] else list(z["info"].values())[0]
    for a, dv in z["dirs"].items():
        L = sorted(map(int, dv)); up = 0; ss = 0
        for l in L:
            v = np.abs(np.array(dv[str(l)]["vec"])) * np.sqrt(np.maximum(cap[f"m2_{fo}"][at[l]], 0)) * W.scale(l)
            up = up + v; ss += float((v ** 2).sum())
        n = cap[f"norm_{fo}"][at[L[-1]]]
        print(b, m, a, "layers", len(L), "| sum if all signs agree / activation %.2f, if independent %.2f" % (np.linalg.norm(up) / n, ss ** 0.5 / n), "|", {k: info.get(a, {}).get(k) for k in ("strength", "size_reached_in_steps", "largest edited value")}, "target", info.get("target_size_in_steps"))

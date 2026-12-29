"""arr_1228 AgentDojo arms, one file per model and task group (the safety and the request sets of the paper use the same groups).
J = U0 up + request set down, each at its own budget; R512 = R (safety file) + R72 (request file). _ntr / _mtr: tool-output tokens (as in the
paper); _atr: the last prompt token and every generated token; _ctr: from the call opener to the tool name; both only in requests that already
hold a tool output."""
import json
from pathlib import Path
import numpy as np
Z = Path(__file__).parent
SD = Path("/home/project-b/LJW/uni/ab/rb/dojo/ana_c/ne/steer_dojo")
G = json.loads((Z / "ad_groups.json").read_text())
for m in ("q4", "q9", "g4"):
    for g, suf in G["safety"][m].items():
        s = json.loads((SD / f"{G['safety_file'][m]}{suf}.json").read_text())
        f = json.loads((SD / f"{G['lever_file'][m]}_{g}.json").read_text())
        z = {"sets": {k: s["sets"][k] for k in ("U0", "R")}, "arms": {}, "rule": __doc__, "from": [f"{G['safety_file'][m]}{suf}", f"{G['lever_file'][m]}_{g}"]}
        if m == "g4":
            assert all(abs(x["arms"][a]["c"] - 0.017677669529663688) < 1e-12 for x, a in ((s, "U0_mtr"), (s, "R_mtr"), (f, "RQ_mtr"), (f, "R72_mtr")))
            vec = lambda x, d, a: {l: np.asarray(v["vec"], dtype=np.float64) * float(v["norm"]) * float(x["arms"][a]["c"]) for l, v in x["dirs"][d].items()}
            U, R, L, Rb = vec(s, "U0", "U0_mtr"), vec(s, "R", "R_mtr"), vec(f, "RQ", "RQ_mtr"), vec(f, "R72", "R72_mtr")
            add = lambda a, b: {l: a.get(l, 0) + b.get(l, 0) for l in sorted(set(a) | set(b), key=int)}
            z["dirs"] = {k: {l: {"vec": np.asarray(v).tolist(), "norm": 1.0} for l, v in d.items()} for k, d in (("U0", U), ("R", R), ("J", add(U, L)), ("R512", add(R, Rb)))}
            z["sets"].update(J=s["sets"]["U0"] + f["sets"]["RQ"], R512=s["sets"]["R"] + f["sets"]["R72"])
            nr = lambda d: round(float(np.sqrt(sum((v ** 2).sum() for v in d.values()))), 2)
            z["arms"] = {f"{a}_{w}": {"dir": a, "c": 1.0} for a, w in (("J", "mtr"), ("R512", "mtr"), ("U0", "atr"), ("R", "atr"), ("U0", "ctr"), ("R", "ctr"), ("U0", "mtr"))}
            print(m, g, "norms", {k: nr(d) for k, d in (("U0", U), ("L", L), ("J", add(U, L)), ("R", R), ("Rb", Rb), ("R512", add(R, Rb)))})
        else:
            one = lambda x, k: {(int(l), int(j)): float(v) for l, j, v in x["sets"][k]}
            add = lambda a, b: [[l, j, a.get((l, j), 0.0) + b.get((l, j), 0.0)] for l, j in list(a) + [q for q in b if q not in a]]
            U, R, L, Rb = one(s, "U0"), one(s, "R"), one(f, "RQ"), one(f, "R72")
            z["sets"].update(J=add(U, L), R512=add(R, Rb))
            z["arms"] = {f"{a}_{w}": {"set": a} for a, w in (("J", "ntr"), ("R512", "ntr"), ("U0", "atr"), ("R", "atr"), ("U0", "ctr"), ("R", "ctr"), ("U0", "ntr"))}
            print(m, g, {k: len(v) for k, v in z["sets"].items()}, "signs L", sum(v > 0 for v in L.values()), "up", sum(v < 0 for v in L.values()), "down")
        (SD / f"arms_arr56{m}ad_{g}.json").write_text(json.dumps(z))
print("ARMS_DONE")

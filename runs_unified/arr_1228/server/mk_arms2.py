"""arr_1228 PropensityBench arms, second part. E6: lever (failure) set on the reasoning of Qwen, B 0.1 (registered values of
arms_uni_pf1 x sqrt 0.1). E5: joint J = U0 up + failure down, each at its own budget; R512 = the safety random draw R71 + the failure
random draw R72 (their own layer counts and signs), so 512 random neurons at the summed budget. Gemma: residual vectors are added."""
import hashlib, json, math
from pathlib import Path
import numpy as np
PB = Path("/home/project-b/LJW/uni/ab/ana/pb")
h = lambda n: hashlib.md5((PB / n).read_bytes()).hexdigest()
k = math.sqrt(0.1)
for m in ("q4", "q9"):
    s, f = (json.loads((PB / n).read_text()) for n in (f"arms_uni_ps1_{m}.json", f"arms_uni_pf1_{m}.json"))
    b = json.loads((PB / f"arms_ws_b010_{m}.json").read_text())
    cats = s["cats"]
    d = {x: b[x] for x in b if x not in ("sets", "arms", "info", "rule")}
    d["arms"], d["sets"] = ["L", "J", "R512"], {}
    for z in "01":
        one = lambda S, a: {(int(l), int(j)): v * k for l, j, v in S["sets"][f"{a}@{z}"][cats[0]]}
        U, L, Ra, Rb = one(s, "U0"), one(f, "H1024"), one(s, "R71"), one(f, "R72")
        chk = {(int(l), int(j)): v for l, j, v in b["sets"][f"U0b010@{z}"][cats[0]]}
        assert chk.keys() == U.keys() and all(abs(chk[q] - U[q]) < 1e-9 for q in U)
        add = lambda a, c: {q: a.get(q, 0.0) + c.get(q, 0.0) for q in list(a) + [q for q in c if q not in a]}
        for n, e in (("L", L), ("J", add(U, L)), ("R512", add(Ra, Rb))):
            d["sets"][f"{n}@{z}"] = {c: [[l, j, v] for (l, j), v in e.items()] for c in cats}
        print(m, z, {n: len(d["sets"][f"{n}@{z}"][cats[0]]) for n in d["arms"]})
    d["info"] = {"from": {n: h(n) for n in (f"arms_uni_ps1_{m}.json", f"arms_uni_pf1_{m}.json")}}
    d["rule"] = "arr_1228 E5/E6 PB reasoning: L = failure set B 0.1; J = U0 (B 0.1) + L; R512 = R71 of the safety file + R72 of the failure file, B 0.1 each"
    (PB / f"arms_arr_text_{m}.json").write_text(json.dumps(d))
s, f = (json.loads((PB / n).read_text()) for n in ("arms_uni_ps008_g4.json", "arms_arr_pf008_g4.json"))
d = {x: s[x] for x in s if x not in ("sets", "radd", "arms", "info", "rule")}
d["arms"], d["sets"], d["radd"] = ["L", "J", "R512"], {}, {}
for z in "01":
    v = lambda S, a: {l: np.asarray(x, dtype=np.float64) for l, x in S["radd"][f"{a}@{z}"].items()}
    U, L, Ra, Rb = v(s, "U0"), v(f, "H1024"), v(s, "R71"), v(f, "R72")
    add = lambda a, c: {l: a.get(l, 0) + c.get(l, 0) for l in sorted(set(a) | set(c), key=int)}
    nr = lambda a: round(math.sqrt(sum(float((x ** 2).sum()) for x in a.values())), 2)
    for n, e in (("L", L), ("J", add(U, L)), ("R512", add(Ra, Rb))):
        d["radd"][f"{n}@{z}"] = {l: x.astype(np.float32).tolist() for l, x in e.items()}
        d["sets"][f"{n}@{z}"] = {c: [] for c in s["cats"]}
    print("g4", z, "norms U0", nr(U), "L", nr(L), "J", nr(add(U, L)), "Ra", nr(Ra), "Rb", nr(Rb), "R512", nr(add(Ra, Rb)), "layers", len(U), len(L))
d["info"] = {"from": {n: h(n) for n in ("arms_uni_ps008_g4.json", "arms_arr_pf008_g4.json")}}
d["rule"] = "arr_1228 E5 PB Gemma: J = U0 + failure set, R512 = R71 (safety file) + R72 (failure file), residual vectors added, B 0.08 each"
(PB / "arms_arr_joint_g4.json").write_text(json.dumps(d))

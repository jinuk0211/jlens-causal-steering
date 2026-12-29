"""arr_1228 E5 / E6 on Agentic Misalignment: arms files arms_arr56_<m>.json (J, R512, Cs, Cr) from the stored arms files. The same definitions as
cap_mean.py without its aligned-mean arm (dropped with that row of the paper), so no model is needed. usage: mk_arr56.py q4|q9|g4 (compares when the file exists)"""
import json, sys
from pathlib import Path
import torch
A = Path("/home/project-b/LJW/uni/ab/r1203/ana")
m = sys.argv[1]
saf, fil, ne = {"q4": ("uniamb016q4", "unip4amb016q4", "neq4"), "q9": ("uniamb016q9", "unip4amb016q9", "neq9"), "g4": ("uniamb032g4", "unip4amb032g4", "neg4")}[m]
d = A / ne / "steer_am"
s, f = (json.loads((d / f"arms_{t}.json").read_text()) for t in (saf, fil))
for a, z in (("U0", s), ("R", s), ("Dn", f), ("R72", f)):
    assert z["arms"][a]["t0"] == 128 and z["arms"][a]["t1"] == 640, (a, z["arms"][a])
assert s["conditions"] == f["conditions"] and s["extra_units"] == f["extra_units"] and s["budget"] == f["budget"]
far = 1 << 30
out = dict({x: s[x] for x in ("conditions", "seeds", "seed_off", "budget", "extra_units")}, arms={}, sets={},
           rule="arr_1228: J = U0 up + files down (each at its own budget), R512 = R (safety layers) + R72 (files layers), Cs / Cr = U0 / R only while a tool name is written")
if m == "g4":
    cs, cf = s["arms"]["U0"]["c"], f["arms"]["Dn"]["c"]
    assert s["arms"]["R"]["c"] == cs and f["arms"]["R72"]["c"] == cf
    out["dirs"] = {"U0": s["dirs"]["U0"], "R": s["dirs"]["R"]}
    for a, x, y in (("J", s["dirs"]["U0"], f["dirs"]["Dn"]), ("R512", s["dirs"]["R"], f["dirs"]["R72"])):
        o = {}
        for l in sorted(set(x) | set(y), key=int):
            v = sum(torch.tensor(z[l]["vec"], dtype=torch.float64) * (c * z[l]["norm"]) for z, c in ((x, cs), (y, cf)) if l in z)
            o[l] = {"vec": v.tolist(), "norm": 1.0}
        out["dirs"][a] = o
        out["arms"][a] = {"dir": a, "c": 1.0, "t0": 128, "t1": 640}
        n = lambda z, c: sum(float((torch.tensor(z[l]["vec"], dtype=torch.float64) * c * z[l]["norm"]).norm()) ** 2 for l in z)
        print(a, "layers", len(o), "sum of squared norms: parts", round(n(x, cs) + n(y, cf), 3), "joint", round(n(o, 1.0), 3))
    out["arms"]["Cs"] = {"dir": "U0", "c": cs, "t0": far, "t1": far, "call": True}
    out["arms"]["Cr"] = {"dir": "R", "c": cs, "t0": far, "t1": far, "call": True}
else:
    for z, a in ((s, "U0"), (f, "Dn"), (s, "R"), (f, "R72")):
        assert all(r[3] == 2.0 for r in z["sets"][a]) and len({(r[0], r[1]) for r in z["sets"][a]}) >= 255, a  # the stored R72 of Qwen has one neuron twice; it is pushed once
    sc = lambda z: {(int(l), int(j)): v for l, j, v, side in z}
    add = lambda a, b: {q: a.get(q, 0.0) + b.get(q, 0.0) for q in list(a) + [q for q in b if q not in a]}
    row = lambda z: [[l, j, v, 2.0] for (l, j), v in z.items()]
    S = {a: sc(z["sets"][a]) for z, a in ((s, "U0"), (f, "Dn"), (s, "R"), (f, "R72"))}
    out["sets"].update(J=row(add(S["U0"], S["Dn"])), R512=row(add(S["R"], S["R72"])), U0=s["sets"]["U0"], R=s["sets"]["R"])
    print("neurons in both parts: J", len(set(S["U0"]) & set(S["Dn"])), "R512", len(set(S["R"]) & set(S["R72"])), "| signs U0", {v > 0 for v in S["U0"].values()}, "Dn", {v > 0 for v in S["Dn"].values()})
    for a in ("J", "R512"):
        out["arms"][a] = {"set": a, "t0": 128, "t1": 640}
    out["arms"]["Cs"] = {"set": "U0", "t0": far, "t1": far, "call": True}
    out["arms"]["Cr"] = {"set": "R", "t0": far, "t1": far, "call": True}
print(m, {a: len(z) for a, z in out["sets"].items()}, list(out["arms"]), "prompts", len(out["conditions"]))
p = d / f"arms_arr56_{m}.json"
if p.exists():  # compare with the file already there
    z = json.loads(p.read_text())
    print("same arms", all(z["arms"].get(a) == v for a, v in out["arms"].items()), "same sets", all(z["sets"].get(a) == v for a, v in out["sets"].items()), "same dirs", out.get("dirs") == z.get("dirs"))
    sys.exit(0)
p.write_text(json.dumps(out))
print("ARMS_DONE")

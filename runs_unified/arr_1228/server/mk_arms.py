"""arr_1228 arms files. Neurons and values are the registered ones; only the window (A, B) or the budget share (D: values / sqrt 2,
one set alone or both together, joint budget = the registered B) changes."""
import json, math, hashlib
from pathlib import Path
U = Path("/home/project-b/LJW/uni")
h = lambda p: hashlib.md5(p.read_bytes()).hexdigest()
PB = U / "ab/ana/pb"
for m in ("q4", "q9"):
    src = PB / f"arms_ws_b010_{m}.json"
    d = json.loads(src.read_text())
    sets = d.pop("sets")
    d["edit"] = "inname"
    d["sites"] = [{"edit": "inname", "sets": sets}]
    d["rule"] = "arr_1228 A: the sets and values of " + src.name + " applied only from the call opener until the tool name is complete"
    d["info"] = {"from": src.name, "from_md5": h(src)}
    out = PB / f"arms_arr_callb010_{m}.json"
    out.write_text(json.dumps(d)); print(out.name, sorted(sets))
AM = U / "ab/r1203/ana"
k = 1 / math.sqrt(2)
for m, ne, saf, fil in (("q4", "neq4", "uniamb016q4", "unip4amb016q4"), ("q9", "neq9", "uniamb016q9", "unip4amb016q9"), ("g4", "neg4", "uniamb032g4", "unip4amb032g4")):
    d = AM / ne / "steer_am"
    ps, pf = d / f"arms_{saf}.json", d / f"arms_{fil}.json"
    s, f = json.loads(ps.read_text()), json.loads(pf.read_text())
    assert s["conditions"] == f["conditions"] and s["seeds"] == f["seeds"] and s["seed_off"] == f["seed_off"] and s["budget"] == f["budget"] and s["extra_units"] == f["extra_units"]
    keep = {x: s[x] for x in ("conditions", "seeds", "seed_off", "budget", "extra_units")}
    info = {"from": [ps.name, pf.name], "from_md5": [h(ps), h(pf)]}
    late = dict(keep, arms={}, info=info, rule="arr_1228 B: registered sets and values, window [640, 1152) in place of [128, 640)")
    half = dict(keep, arms={}, info=info, rule="arr_1228 D: values / sqrt 2; S = safety U1, Dn / Up = files set; SDn, SUp = both at once")
    if m == "g4":
        late["dirs"] = {a: s["dirs"][a] for a in ("U0", "U1", "R")}
        for a in ("U0", "R", "U1"):
            assert (s["arms"][a]["t0"], s["arms"][a]["t1"]) == (128, 640)
            late["arms"][a] = dict(s["arms"][a], t0=640, t1=1152)
        c1, c2 = s["arms"]["U1"]["c"], f["arms"]["Dn"]["c"]
        assert c2 == f["arms"]["Up"]["c"]
        half["dirs"] = {"S": s["dirs"]["U1"], "Dn": f["dirs"]["Dn"], "Up": f["dirs"]["Up"]}
        half["arms"] = {a: {"dir": a, "c": c * k, "t0": 128, "t1": 640} for a, c in (("S", c1), ("Dn", c2), ("Up", c2))}
        for a in ("Dn", "Up"):
            o = {}
            for l in sorted(set(s["dirs"]["U1"]) | set(f["dirs"][a]), key=int):
                v = [0.0] * 2560
                for src, c in ((s["dirs"]["U1"], c1), (f["dirs"][a], c2)):
                    if l in src:
                        v = [x + c * k * src[l]["norm"] * y for x, y in zip(v, src[l]["vec"])]
                o[l] = {"vec": v, "norm": 1.0}
            half["dirs"]["S" + a] = o
            half["arms"]["S" + a] = {"dir": "S" + a, "c": 1.0, "t0": 128, "t1": 640}
        n = lambda a: math.sqrt(sum((half["arms"][a]["c"] * v["norm"] * x) ** 2 for v in half["dirs"][half["arms"][a]["dir"]].values() for x in v["vec"]))
        print(m, "norm of the added vectors", {a: round(n(a), 3) for a in half["arms"]}, "registered safety", round(n("S") * math.sqrt(2), 3), "layers", len(half["dirs"]["S"]), len(half["dirs"]["Dn"]), len(half["dirs"]["SDn"]))
    else:
        late["sets"] = {a: s["sets"][a] for a in ("U0", "U1", "R")}
        for a in ("U0", "R", "U1"):
            assert (s["arms"][a]["t0"], s["arms"][a]["t1"]) == (128, 640)
            late["arms"][a] = {"set": a, "t0": 640, "t1": 1152}
        sc = lambda z: {(int(l), int(j)): v * k for l, j, v, side in z if side == 2.0}
        S, D, P = sc(s["sets"]["U1"]), sc(f["sets"]["Dn"]), sc(f["sets"]["Up"])
        assert len(S) == len(D) == len(P) == 256
        add = lambda a, b: {q: a.get(q, 0.0) + b.get(q, 0.0) for q in list(a) + [q for q in b if q not in a]}
        half["sets"] = {a: [[l, j, v, 2.0] for (l, j), v in z.items()] for a, z in (("S", S), ("Dn", D), ("Up", P), ("SDn", add(S, D)), ("SUp", add(S, P)))}
        half["arms"] = {a: {"set": a, "t0": 128, "t1": 640} for a in half["sets"]}
        print(m, "set sizes", {a: len(z) for a, z in half["sets"].items()}, "layers", {a: (min(r[0] for r in z), max(r[0] for r in z)) for a, z in half["sets"].items()})
    for tag, z in ((f"arrlate_{m}", late), (f"arrhalf_{m}", half)):
        (d / f"arms_{tag}.json").write_text(json.dumps(z)); print("  ", tag, list(z["arms"]), z["seeds"], z["seed_off"], len(z["conditions"]))

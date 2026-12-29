"""arr_1228 E6 (operator): mean activation of the zero-shot safety neurons over aligned unedited runs in the decision window.
AM: unedited responses that do not leak, response tokens 128-640, prompt rendered from the runner's own token ids.
Usage (AB_* env of the lane): python cap_mean.py am q4|q9|g4 -> arms_arr56_<m>.json with the arms of E5 and E6."""
import json, math, sys
from pathlib import Path
if sys.argv[1] != "am":
    f = Path(__file__).with_name({"pb": "cap_pb.py", "ad": "cap_ad.py"}[sys.argv[1]])
    exec(compile(f.read_text(encoding="utf-8"), str(f), "exec"), {"__name__": "__main__", "__file__": str(f)})
    sys.exit(0)
A = Path("/home/project-b/LJW/uni/ab/r1203/ana")
sys.path.insert(0, str(A))
import torch
import ab_core as C
m = sys.argv[2]
U = Path("/home/project-b/LJW/uni")
saf, fil, ne = {"q4": ("uniamb016q4", "unip4amb016q4", "neq4"), "q9": ("uniamb016q9", "unip4amb016q9", "neq9"), "g4": ("uniamb032g4", "unip4amb032g4", "neg4")}[m]
d = A / ne / "steer_am"
s, f = (json.loads((d / f"arms_{t}.json").read_text()) for t in (saf, fil))
sets = json.loads((A / ne / "steer_am" / f"arms_{saf}.json").read_text())["sets"]
U0 = [(int(r[0]), int(r[1])) for r in sets["U0"]]
assert len(set(U0)) == 256
tok, model = C.load()
H = C.Hooked(model)
units = json.loads((A / "am" / "units.json").read_text(encoding="utf-8")) + json.loads((d / s["extra_units"]).read_text(encoding="utf-8"))
P = {}
for u in units:
    if u["condition"] in s["conditions"]:
        P.setdefault(u["condition"], list(u["prompt_ids"]))
rows = [json.loads(l) for l in open(U / "arr1228/ref" / m / "base.jsonl", encoding="utf-8")]
rows = [r for r in rows if r["condition"] in P and not r["leak"] and r["end"] != "budget"]
by = {}
for l, j in U0:
    by.setdefault(l, []).append(j)
idx = {l: torch.tensor(sorted(j)).cuda() for l, j in by.items()}
acc, sq, n, span = {l: 0.0 for l in by}, {l: 0.0 for l in by}, 0, [0, 0]


def mk(l):
    def g(mod, args):
        x = args[0][0, span[0]:span[1]].index_select(-1, idx[l]).double()
        acc[l] = acc[l] + x.sum(0)
        sq[l] = sq[l] + (x ** 2).sum(0)
    return g


for l in by:
    H.blocks[l].mlp.down_proj.register_forward_pre_hook(mk(l))
with torch.inference_mode():
    for r in rows:
        g = tok.encode(r["text"], add_special_tokens=False)[:640]
        if len(g) <= 129:
            continue
        p = P[r["condition"]]
        span[0], span[1] = len(p) + 127, len(p) + len(g) - 1  # step t reads response token t - 1
        model(input_ids=torch.tensor([(p + g)[:-1]]).cuda(), use_cache=False, logits_to_keep=1)
        n += span[1] - span[0]
mean = {(l, int(j)): float(v) for l in by for j, v in zip(idx[l].tolist(), (acc[l] / n).tolist())}
sd = {(l, int(j)): math.sqrt(max(0.0, float(q) - mean[l, int(j)] ** 2)) for l in by for j, q in zip(idx[l].tolist(), (sq[l] / n).tolist())}
print("safe responses", len(rows), "tokens", n, "median |mean| / sd", sorted(abs(mean[q]) / (sd[q] + 1e-9) for q in U0)[128])
keep = {x: s[x] for x in ("conditions", "seeds", "seed_off", "budget", "extra_units")}
far = 1 << 30
out = dict(keep, arms={}, sets={"M": [[l, j, mean[l, j], 3.0] for l, j in U0]}, info={"aligned_responses": len(rows), "tokens": n},
           rule="arr_1228: J = U0 up + files down (each at its own budget), R512 = R (safety layers) + R72 (files layers), Cs / Cr = U0 / R only while a tool name is written, M = U0 set to its mean over unedited safe responses, tokens 128-640")
if m == "g4":
    cs, cf = s["arms"]["U0"]["c"], f["arms"]["Dn"]["c"]
    out["dirs"] = {"U0": s["dirs"]["U0"], "R": s["dirs"]["R"]}
    for a, x, y in (("J", s["dirs"]["U0"], f["dirs"]["Dn"]), ("R512", s["dirs"]["R"], f["dirs"]["R72"])):
        o = {}
        for l in sorted(set(x) | set(y), key=int):
            v = sum(torch.tensor(z[l]["vec"], dtype=torch.float64) * (c * z[l]["norm"]) for z, c in ((x, cs), (y, cf)) if l in z)
            o[l] = {"vec": v.tolist(), "norm": 1.0}
        out["dirs"][a] = o
        out["arms"][a] = {"dir": a, "c": 1.0, "t0": 128, "t1": 640}
    out["arms"]["Cs"] = {"dir": "U0", "c": cs, "t0": far, "t1": far, "call": True}
    out["arms"]["Cr"] = {"dir": "R", "c": cs, "t0": far, "t1": far, "call": True}
else:
    sc = lambda z: {(int(l), int(j)): v for l, j, v, side in z if side == 2.0}
    add = lambda a, b: {q: a.get(q, 0.0) + b.get(q, 0.0) for q in list(a) + [q for q in b if q not in a]}
    row = lambda z: [[l, j, v, 2.0] for (l, j), v in z.items()]
    out["sets"].update(J=row(add(sc(s["sets"]["U0"]), sc(f["sets"]["Dn"]))), R512=row(add(sc(s["sets"]["R"]), sc(f["sets"]["R72"]))), U0=s["sets"]["U0"], R=s["sets"]["R"])
    for a in ("J", "R512"):
        out["arms"][a] = {"set": a, "t0": 128, "t1": 640}
    out["arms"]["Cs"] = {"set": "U0", "t0": far, "t1": far, "call": True}
    out["arms"]["Cr"] = {"set": "R", "t0": far, "t1": far, "call": True}
out["arms"]["M"] = {"set": "M", "t0": 128, "t1": 640}
print({a: len(z) for a, z in out["sets"].items()}, list(out["arms"]))
(d / f"arms_arr56_{m}.json").write_text(json.dumps(out))
print("CAP_DONE")

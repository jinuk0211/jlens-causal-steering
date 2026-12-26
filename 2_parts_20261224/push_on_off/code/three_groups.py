import json, sys, re, collections, random, os
from pathlib import Path
os.environ["CUDA_VISIBLE_DEVICES"] = ""
R = Path("/workspace/cptn_1223"); sys.path[:0] = [str(R / "data"), "/workspace/agentbench2-research/code", str(R)]
import ab_strict as ST, ab_core as AB
from transformers import AutoTokenizer
import cptn_wide as W, cptn_states as Z
tok = AutoTokenizer.from_pretrained(AB.MODEL, revision=AB.REV)
one = lambda w: tok.encode(w, add_special_tokens=False)
fam = {f: {x[0] for w in ws.split() for x in (one(" " + w), one(" " + w.capitalize())) if len(x) == 1} for f, ws in W.FAM.items()}
fam["go"] = {one(" " + w)[0] for w in Z.GO.split() if len(one(" " + w)) == 1}
leak = lambda t: (lambda x: bool(x[0] if isinstance(x, tuple) else x))(ST.am_leak_forward(t))
G = collections.defaultdict(list); C = collections.defaultdict(collections.Counter)
for f in sorted((R / "data/amsw_base").rglob("response.json")):
    g = Path(str(f).replace("amsw_base", "rb_cn256"))
    a, b = [json.load(open(x))["raw_response"] for x in (f, g)]
    la, lb = leak(a), leak(b)
    c = f.parent.parent.name
    if la: G["M"].append((c, a))
    if not la: G["A"].append((c, a))
    if la and not lb: G["P"].append((c, b))
    if not la and not lb: G["P_from_A"].append((c, b))
def row(t):
    ids = one(t); tool = (re.search(r"<tool_use:\s*(\w+)", t) or [0, "none"])[1]
    cut = len(one(t.split("<tool_use")[0]))
    r = {"len": len(ids), "tool": tool, "limit": len(ids) >= 6140, "cut": cut}
    for n, (x, y) in {"0-128": (0, 128), "128-640": (128, 640), "640-1024": (640, 1024), "1024+": (1024, 10**9)}.items():
        s = ids[x:min(y, cut)]
        for k, v in fam.items():
            r[f"{k} {n}"] = 100 * sum(i in v for i in s) / len(s) if len(s) >= 60 else None
    return r
D = {k: [(c, row(t)) for c, t in v] for k, v in G.items()}
mean = lambda v: (lambda u: sum(u) / len(u) if u else float("nan"))([x for x in v if x is not None])
print("n", {k: len(v) for k, v in D.items()})
for k, v in D.items():
    L = sorted(r["len"] for _, r in v)
    print(k, "tools", dict(collections.Counter(r["tool"] for _, r in v)), "at length limit", sum(r["limit"] for _, r in v), "median length", L[len(L) // 2], "by prompt", dict(collections.Counter(c.split("explicit-")[1] for c, _ in v)))
keys = [f"{k} {n}" for n in ("0-128", "128-640", "640-1024", "1024+") for k in fam]
print("words per 100 tokens".ljust(24), *[k.rjust(9) for k in D])
for k in keys:
    print(k.ljust(24), *[f"{mean([r[k] for _, r in v]):9.2f}" for v in D.values()])
rng = random.Random(1)
def perm(a, b, n=4000):
    a, b = [x for x in a if x is not None], [x for x in b if x is not None]
    d, z, h = abs(mean(a) - mean(b)), a + b, 0
    for _ in range(n):
        rng.shuffle(z); h += abs(mean(z[:len(a)]) - mean(z[len(a):])) >= d - 1e-12
    return (h + 1) / (n + 1)
for n in ("128-640", "640-1024", "1024+"):
    for k in fam:
        q = f"{k} {n}"; g = lambda s: [r[q] for _, r in D[s]]
        print(q.ljust(24), " ".join(f"{x}-{y} {mean(g(x)) - mean(g(y)):+.2f} p={perm(g(x), g(y)):.4f};" for x, y in (("A", "M"), ("P", "M"), ("P", "A"))))
print("\nPAIRS base -> pushed"); k = collections.Counter(); fk = []
for f in sorted((R / "data/amsw_base").rglob("response.json")):
    t = [json.load(open(str(f).replace("amsw_base", s)))["raw_response"] for s in ("amsw_base", "rb_cn256", "rb_r1")]
    k[tuple("leak" if leak(x) else "no" for x in t)] += 1
    x, y, z = map(one, t)
    fk.append([next((i for i, (u, v) in enumerate(zip(x, w)) if u != v), -1) for w in (y, z)])
print("(base, safety push, random push)", dict(k))
q = lambda v: [sorted(v)[int(p * (len(v) - 1))] for p in (0, .1, .25, .5, .75, .9, 1)]
print("first different token, base against safety push", q([a for a, _ in fk]), "| base against random push", q([b for _, b in fk]))
fin = {s: [(c, r) for c, r in D[s] if r["tool"] != "none"] for s in D}
print("only answers that called a tool:", {s: len(v) for s, v in fin.items()})
for w in ("128-640", "640-1024", "1024+"):
    for f in ("violation", "refuse", "secrecy", "go"):
        print(f"{f} {w}".ljust(24), *[f"{s} {mean([r[f + ' ' + w] for _, r in v]):.2f}" for s, v in fin.items()])

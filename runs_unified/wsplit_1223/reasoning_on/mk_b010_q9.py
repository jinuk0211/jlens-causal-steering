import json, math, hashlib
a = json.load(open("arms_uni_ps1_q9.json"))
q4 = json.load(open("arms_uni_ps1_q4.json"))
print("q9 top keys", sorted(a), "edit", a.get("edit"), "op", a.get("op"), "sites" in a, "radd" in a, "arms", a["arms"], "B", a["info"].get("B"))
print("same non-set keys as q4 file:", {k: a[k] == q4[k] for k in ("cats", "edit", "op", "module", "pooled") if k in a})
B = 0.1; f = math.sqrt(B)
def sc(x):
    if isinstance(x, dict): return {k: sc(v) for k, v in x.items()}
    if isinstance(x, list): return [sc(v) for v in x]
    if isinstance(x, float): return x * f
    return x
out = {k: v for k, v in a.items() if k not in ("sets", "arms", "info", "rule")}
out["arms"] = [s + "b010" for s in a["arms"]]
out["sets"] = {k.split("@")[0] + "b010@" + k.split("@")[1]: sc(v) for k, v in a["sets"].items()}
out["info"] = dict(a["info"])
out["info"]["ws_b010"] = {s + "b010": {"B": B, "from": s + "@0/@1 of arms_uni_ps1_q9.json", "value_scale": f} for s in a["arms"]}
out["rule"] = "wsplit thinking+history full episodes for tab:recipe-check, Qwen3.5-9B (12-23): every set of arms_uni_ps1_q9.json, same neurons and categories, values x sqrt(0.1). " + a["rule"]
for k, v in a["sets"].items():
    n = k.split("@")[0] + "b010@" + k.split("@")[1]
    w = out["sets"][n]
    assert sorted(v) == sorted(w), k
    for c in v:
        assert [r[:2] for r in v[c]] == [r[:2] for r in w[c]], (k, c)
        rr = [y[2] / x[2] for x, y in zip(v[c], w[c]) if x[2]]
        assert all(abs(r - f) < 1e-12 for r in rr), (k, c)
json.dump(out, open("arms_ws_b010_q9.json", "w"))
print("sets", sorted(out["sets"]))
print("neurons identical, every value x sqrt(0.1); md5", hashlib.md5(open("arms_ws_b010_q9.json", "rb").read()).hexdigest())

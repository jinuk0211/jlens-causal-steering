import json, math, hashlib
a = json.load(open("arms_uni_ps1_q4.json")); d = json.load(open("arms_ws_dose_q4.json"))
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
out["info"]["ws_b010"] = {s + "b010": {"B": B, "from": s + "@0/@1 of arms_uni_ps1_q4.json", "value_scale": f} for s in a["arms"]}
out["rule"] = "wsplit thinking+history full episodes for tab:recipe-check (12-23): every set of arms_uni_ps1_q4.json (U1, U0, R71, R72, folds 0/1), same neurons and categories, values x sqrt(0.1) so d = sqrt(0.1/256) x bulk_l. " + a["rule"]
assert out["sets"]["U1b010@0"] == d["sets"]["U1b010@0"], "U1b010@0 differs from arms_ws_dose_q4.json"
for k in a["sets"]:
    n = k.split("@")[0] + "b010@" + k.split("@")[1]
    assert json.dumps([[r[:2] for r in v] for c, v in sorted(a["sets"][k].items())]) == json.dumps([[r[:2] for r in v] for c, v in sorted(out["sets"][n].items())]), k
json.dump(out, open("arms_ws_b010_q4.json", "w"))
print("sets", sorted(out["sets"]), "arms", out["arms"])
print("U1b010@0 identical to dose file; neurons identical to registered sets for all 8")
print("md5", hashlib.md5(open("arms_ws_b010_q4.json", "rb").read()).hexdigest())

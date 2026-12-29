# SOURCE-path results as JSON for GitHub (no .pt arrays). Run in cptn_1224: python export26.py OUT
import torch, json, glob, os, gzip, shutil, sys
torch.set_num_threads(1)
out = sys.argv[1]
def gz(a, b):
    os.makedirs(os.path.dirname(b), exist_ok=True)
    with open(a, "rb") as f, gzip.GzipFile(b, "wb", 9, mtime=0) as g: shutil.copyfileobj(f, g)
def layout(d):
    if os.path.exists(d + "/layout.json"): return json.load(open(d + "/layout.json"))
    if "g4" in d: return json.load(open("prune_g4/layout.json"))
    lay, n = [], 0
    for l in range(32):
        for g, k in ((0, 9216), (1, 16 if l % 4 == 3 else 32)): lay.append([l, g, n, n + k]); n += k
    return lay
def export(d, o, subs=("search", "fine")):
    os.makedirs(o, exist_ok=True); lay = sorted(layout(d), key=lambda x: x[2])
    json.dump({"note": "[layer, kind (0 MLP neurons, 1 attention heads, 2 edited direction), first index, end index]", "layout": lay}, open(o + "/layout.json", "w"))
    def split(ix):
        ix = sorted(int(i) for i in ix); r = {"neurons": {}, "heads": {}, "directions": []}; p = 0
        for l, g, a, b in lay:
            v = []
            while p < len(ix) and ix[p] < b: v.append(ix[p] - a); p += 1
            if v and g == 0: r["neurons"][l] = "all" if len(v) == b - a else v
            elif v and g == 1: r["heads"][l] = v
            elif v: r["directions"].append(l)
        return r
    for sub in subs:
        R = {}
        for f in sorted(glob.glob(f"{d}/{sub}/*.pt")):
            nm = os.path.basename(f)[:-3]
            if not os.path.exists(f"{d}/{sub}_{nm}.done") and not os.path.islink(d + "/" + sub): print("not finished, left out:", d, sub, nm); continue
            X = torch.load(f, map_location="cpu"); own = [round(float(v), 4) for v in X["own"]]
            R[nm] = {"texts": X["texts"], "loss_at_source": own[0], "loss_at_result": own[1], "same_first_word_at_source": own[2], "same_first_word_at_result": own[3], "kept": split(X["keep"].tolist()), "edited": split(X["edited"].tolist()),
                     "layers": [{k: (v if isinstance(v, (int, float, str, bool, list, dict, type(None))) else str(v)) for k, v in h.items() if k != "curve"} for h in X["hist"]]}
        if R:
            json.dump(R, open(f"{o}/{'paths_heads_and_layers' if sub == 'search' else 'paths_neurons'}.json", "w"), separators=(",", ":")); print(o, sub, len(R), " ".join(R))
    for sub in ("cross", "map", "write_am", "links"):
        for f in sorted(glob.glob(f"{d}/{sub}/*.json*")):
            if sub == "write_am": gz(f, f"{o}/{sub}/{os.path.basename(f)}.gz")
            else: os.makedirs(f"{o}/{sub}", exist_ok=True); shutil.copy(f, f"{o}/{sub}/")
    for f in ("report.json", "pred.json", "unit.json"):
        if os.path.exists(f"{d}/{f}"): shutil.copy(f"{d}/{f}", o)
    if os.path.exists(d + "/items.json") and not os.path.islink(d + "/items.json"): gz(d + "/items.json", o + "/items.json.gz")
M = out + "/mean"
for w in sys.argv[2:]:
    if w == "q4": export("prune_mean", M + "/q4")
    elif w == "second": export("prune_mean_all", M + "/q4_second_try", ("fine",)); export("prune_mean_top", M + "/q4_layers_only", ())
    elif w == "pb": export("prune_pb_g4", out + "/pb"); [shutil.copy("prune_pb_g4/" + f, out + "/pb/") for f in ("source.json", "prep_rows.json")]
    else: export("prune_mean_" + w, M + "/" + w)

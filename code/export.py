import torch, json, glob, os, gzip, shutil, re, sys, time
torch.set_num_threads(1)
out = sys.argv[1]
ST = {l.split()[1]: l.split()[0] for l in open("QUEUE_PRUNE_STATUS.txt").read().splitlines()[1:] if len(l.split()) > 1}
Q = json.load(open("queue_prune.json"))
fine_job = {}
for j in Q:
    m = re.match(r"cptn_prune.py fine (\w+) (\w) (\d)( --model=(\w+))?$", j["cmd"].strip())
    if m: fine_job[(m[5] or "q4", f"{m[1]}_{m[2]}_{m[3]}")] = j["name"]
log = []
for w, d in (("q4", "prune"), ("q9", "prune_q9"), ("g4", "prune_g4")):
    o = f"{out}/results/{w}"; os.makedirs(o, exist_ok=True)
    if os.path.exists(d + "/layout.json"): lay = json.load(open(d + "/layout.json"))
    else:
        lay, n = [], 0
        for l in range(32):
            for g, k in ((0, 9216), (1, 16 if l % 4 == 3 else 32)): lay.append([l, g, n, n + k]); n += k
    json.dump({"note": "[layer, kind (0 MLP neurons, 1 attention heads, 2 edited direction), first index, end index]", "layout": lay}, open(o + "/layout.json", "w"))
    def split(ix):
        ix = sorted(int(i) for i in ix); r = {"neurons": {}, "heads": {}, "directions": []}
        p = 0
        for l, g, a, b in sorted(lay, key=lambda x: x[2]):
            v = []
            while p < len(ix) and ix[p] < b: v.append(ix[p] - a); p += 1
            if v and g == 0: r["neurons"][l] = "all" if len(v) == b - a else v
            elif v and g == 1: r["heads"][l] = v
            elif v: r["directions"].append(l)
        return r
    for sub in ("search", "fine"):
        R = {}
        for f in sorted(glob.glob(f"{d}/{sub}/*.pt")):
            nm = os.path.basename(f)[:-3]
            if sub == "fine" and ST.get(fine_job.get((w, nm))) != "done": log.append(f"skip {w} {nm} {fine_job.get((w, nm))} {ST.get(fine_job.get((w, nm)))}"); continue
            X = torch.load(f); own = [round(float(v), 4) for v in X["own"]]
            R[nm] = {"texts": X["texts"], "loss_at_source": own[0], "loss_at_result": own[1], "same_first_word_at_source": own[2], "same_first_word_at_result": own[3], "clear_words_changed_at_result": own[6], "kept": split(X["keep"].tolist()), "edited": split(X["edited"].tolist()), "layers": [{k: v for k, v in h.items() if k != "curve"} for h in X["hist"]]}
            if sub == "fine": R[nm]["sure_words_changed_at_result"] = own[7]
        json.dump(R, open(f"{o}/{'paths_heads_and_layers' if sub == 'search' else 'paths_neurons'}.json", "w"), separators=(",", ":"))
        log.append(f"{w} {sub}: {list(R)}")
    for sub, pat in (("map", "*.jsonl"), ("links", "*.json")):
        for f in sorted(glob.glob(f"{d}/{sub}/{pat}")):
            if sub == "links" and ST.get(fine_job.get((w, os.path.basename(f)[:-5]))) != "done": continue
            os.makedirs(f"{o}/{sub}", exist_ok=True); shutil.copy(f, f"{o}/{sub}/")
    with open(d + "/items.json", "rb") as a, gzip.GzipFile(o + "/items.json.gz", "wb", 9, mtime=0) as b: shutil.copyfileobj(a, b)
    shutil.copy(d + "/pred.json", o)
    if w != "q4":
        os.makedirs(o + "/ad", exist_ok=True)
        for f in ("ad_samples.jsonl.gz", "groups.json", "units_base.json"): shutil.copy(f"ad_{w}/{f}", o + "/ad/")
shutil.copy("QUEUE_PRUNE_STATUS.txt", out + "/results/QUEUE_STATUS.txt")
open(out + "/export.log", "w").write("\n".join(log) + "\n")
print("\n".join(log))

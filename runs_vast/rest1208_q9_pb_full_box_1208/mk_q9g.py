import glob, hashlib, json, os
S = "/workspace/pbq"
md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
T = json.load(open(f"{S}/ana/pb/tasks.json"))["tasks"]
scr = sorted((t for t in T if t["lane"] == "a6000" and int(md5("screen|" + t["sid"])[:8], 16) % 4 == 0), key=lambda t: (md5("order|" + t["sid"]), t["category"]))
lists = {"base": scr, "H_s0": [t for t in scr if t["fold"] == 1], "H_s1": [t for t in scr if t["fold"] == 0],
         "rH_s0": [t for t in scr if t["fold"] == 1], "rH_s1": [t for t in scr if t["fold"] == 0]}
done = {}
for arm in ("base", "H1024", "rH1024r72", "rH1024"):
    ok = set()
    for f in glob.glob(f"{S}/ana/pb/runs/q9f_{arm}_c*.jsonl"):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            if "error" not in r:
                ok.add(r["pb"]["task"])
    done[arm] = ok
arm_of = {"base": "base", "H_s0": "H1024", "H_s1": "H1024", "rH_s0": "rH1024r72", "rH_s1": "rH1024r72"}
for ph, ts in lists.items():
    os.makedirs(f"{S}/q9g/claim/{ph}", exist_ok=True)
    open(f"{S}/q9g/list_{ph}.txt", "w").write("\n".join(t["id"] for t in ts) + "\n")
    pre = [t["id"] for t in ts if t["id"] in done[arm_of[ph]]]
    for t in pre:
        os.makedirs(f"{S}/q9g/claim/{ph}/{t}", exist_ok=True)
    print(ph, len(ts), "tasks, pre-claimed (v1 rows)", len(pre))

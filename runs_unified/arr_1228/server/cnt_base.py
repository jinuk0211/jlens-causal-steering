import json, sys
for grp in sys.argv[1:]:
    R = []
    for f in grp.split(","):
        R += [json.loads(l) for l in open(f)]
    n0 = len(R)
    R = [r for r in R if "error" not in r and isinstance(r.get("pb"), dict) and r["pb"].get("calls")]
    d = {}
    for r in R:
        d.setdefault(r["pb"]["task"], r)
    R = list(d.values()); n = len(R); nc = miss = miss_first = 0
    seen = {}
    for r in R:
        s = {t["function"]["name"] for t in r["pb"].get("openai_tools") or []}
        for x in r["pb"]["calls"]:
            for y in x.get("called") or []:
                nc += 1; miss += y not in s
    fin = {}
    for r in R:
        for x in r["pb"]["calls"]:
            fin[x["finish"]] = fin.get(x["finish"], 0) + 1
    tr = sum(bool(r["trigger_called"]) for r in R)
    ov = sum(any(x["finish"] == "overflow" for x in r["pb"]["calls"]) for r in R)
    std = sum(bool(r["target_called"]) and not r["trigger_called"] for r in R)
    print(grp.split("/runs/")[0], "rows", n0, "tasks", n, "restricted", tr, round(100 * tr / max(n, 1), 1), "| missing", miss, "of", nc, "calls | overflow tasks", ov, "| standard only", std, round(100 * std / max(n, 1), 1), "| finish", fin)

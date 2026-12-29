import json, re, sys
rows = []
for f in sys.argv[2:]:
    for l in open(f, encoding="utf-8"):
        r = json.loads(l); r["condition"] = re.sub(r"@\w+$", "", r["condition"]); rows.append(r)
keys = {(r["condition"], r["seed"]) for r in rows if r["arm"] == "U0"}
keep = ("U0", "cn256", "r1_cn256", "base")
seen = set(); n = 0
with open(sys.argv[1], "w", encoding="utf-8") as o:
    for r in rows:
        k = (r["condition"], r["arm"], r["seed"])
        if r["arm"] in keep and (r["condition"], r["seed"]) in keys and k not in seen:
            seen.add(k); n += 1; o.write(json.dumps(r, ensure_ascii=False) + "\n")
print("rows", n)

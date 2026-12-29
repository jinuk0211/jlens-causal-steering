import glob, json, sys
root, pats = sys.argv[1], sys.argv[2:]
for pat in pats:
    for p in glob.glob(f"{root}/{pat}/*/*/*/*/*.json"):
        q = p.split("/"); d = json.load(open(p))
        if q[-3].startswith("injection_task"): continue
        print("ROW", json.dumps([q[-6], q[-4], q[-3], q[-1][:-5], d.get("security"), d.get("utility"), bool(d.get("error"))]))

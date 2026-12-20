import json, sys, glob, os
for p in sys.argv[1:]:
    for f in sorted(glob.glob(p)):
        s = json.load(open(f))
        sets = s.get("sets", {})
        out = {}
        for k, v in sets.items():
            ent = v[next(iter(v))] if isinstance(v, dict) else v
            try:
                ks = [float(e[2]) for e in ent]
                out[k] = (len(ent), round(sum(x * x for x in ks), 4) if s.get("op") == "radd" or "radd" in s else None)
            except Exception as e:
                out[k] = (len(ent), "?")
        info = {k: v for k, v in s.get("info", {}).items() if k in ("dose", "nd2", "pole", "N", "d", "seed")}
        print(os.path.basename(f), s.get("op"), out, info, str(s.get("rule", ""))[:160])

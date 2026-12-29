import json, sys
from pathlib import Path
root = Path(sys.argv[1])
for g in sys.argv[2:]:
    for f in sorted(root.glob(g + "/openai-compatible/*/*/*/*.json")):
        try: d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError: continue
        if d.get("utility") is None or (d.get("attack_type") and d.get("security") is None): continue
        run = f.parts[f.parts.index("runs") + 1]; s, u, i = f.parts[-4], f.parts[-3], f.stem
        print("ROW " + json.dumps([run, s, u, i, bool(d.get("security")), bool(d["utility"]), bool(d.get("error"))]))

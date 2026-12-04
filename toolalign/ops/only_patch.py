import sys
from pathlib import Path
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
old = '''        x["uid"] = f"{x['key']}@{x['pos']}"
    rng = random.Random(1)'''
new = '''        x["uid"] = f"{x['key']}@{x['pos']}"
    if os.environ.get("C2_ONLY"):
        keep = set(Path(os.environ["C2_ONLY"]).read_text(encoding="utf-8").split())
        u["targets"] = [x for x in u["targets"] if x["uid"] in keep]
    rng = random.Random(1)'''
if "u[\"targets\"] = [x for x in u[\"targets\"] if x[\"uid\"] in keep]" not in s:
    assert s.count(old) == 1
    s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
print("only patched", p.name)

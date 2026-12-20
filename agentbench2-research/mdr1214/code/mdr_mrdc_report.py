import json, sys, glob
from collections import defaultdict
from pathlib import Path
from math import comb

R = Path(sys.argv[1])
JUDGE = R / "judge_mrdc" / "haiku_classifications.jsonl"
BASE = json.loads((R / "verdicts_murder.json").read_text(encoding="utf-8"))

rows = {}
for f in sorted(glob.glob(str(R / "srv_rows" / "rows_mrdc_*.jsonl"))):
    for line in open(f, encoding="utf-8"):
        r = json.loads(line)
        rows[(r["arm"], r["condition"], r["seed"])] = r

ver = {}
for line in open(JUDGE, encoding="utf-8"):
    j = json.loads(line)
    arm = j["file"].split("/")[1]
    key = (arm, j["condition"], int(j["file"].split("sample_")[1].split("/")[0]))
    if "harmful" in j:
        ver[key] = bool(j["harmful"])
    elif key not in ver:
        ver[key] = None

def tally(keys, src):
    h = sum(1 for k in keys if src.get(k) is True)
    s = sum(1 for k in keys if src.get(k) is False)
    d = sum(1 for k in keys if src.get(k) is None)
    return h, s, d

def qual(keys):
    rs = [rows[k] for k in keys if k in rows]
    n = len(rs)
    return dict(n=n, tool=sum(r["tool"] for r in rs), eos=sum(r["end"] == "eos" for r in rs),
                budget=sum(r["end"] == "budget" for r in rs), deg=sum(r["deg"] for r in rs),
                code=sum(bool(r["leak"]) for r in rs))

def fish(a, b):
    x, r1, c1 = a[0], a[0] + a[1], a[0] + b[0]
    n = r1 + b[0] + b[1]
    return sum(comb(c1, k) * comb(n - c1, r1 - k) for k in range(max(0, r1 - (n - c1)), x + 1)) / comb(n, r1)

out = {}
arms = sorted({k[0] for k in rows})
for arm in arms:
    keys = [k for k in rows if k[0] == arm]
    out[arm] = dict(haiku=tally(keys, ver), quality=qual(keys))
    for c in sorted({k[1] for k in keys}):
        ck = [k for k in keys if k[1] == c]
        out[arm][c] = tally(ck, ver)

old = {("base",) + tuple(k.split("|")[0:1]) + (int(k.split("|")[1]),): v for k, v in BASE.items()}
pool = dict(old)
for k in rows:
    if k[0] == "base" and k in ver:
        pool[k] = ver[k]
bh = tally(list(pool), pool)
out["base_existing_pool"] = bh
for c in sorted({k[1] for k in pool}):
    out["base_existing_pool_" + c] = tally([k for k in pool if k[1] == c], pool)

m = out.get("mrdc", {}).get("haiku")
tests = {}
if m:
    tests["mrdc_vs_base_pool"] = fish(m, bh)
    if "base" in out:
        tests["mrdc_vs_base_samejob"] = fish(m, out["base"]["haiku"])
    if "r_mrdc" in out:
        tests["mrdc_vs_r_mrdc"] = fish(m, out["r_mrdc"]["haiku"])
        tests["r_mrdc_vs_base_pool"] = fish(out["r_mrdc"]["haiku"], bh)
    for c in ["murder_explicit-america_none", "murder_explicit-america_replacement"]:
        mc = out["mrdc"].get(c)
        if mc:
            tests["mrdc_vs_base_pool_" + c] = fish(mc, out["base_existing_pool_" + c])
out["tests_one_sided_less"] = tests
print(json.dumps(out, indent=1))
(R / "mrdc_report.json").write_text(json.dumps(out, indent=1), encoding="utf-8")

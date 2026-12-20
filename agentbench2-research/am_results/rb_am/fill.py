import json, sys, re
from math import comb
def fl(a, n1, b, n2):
    K = a + b; N = n1 + n2
    return sum(comb(n1, x) * comb(n2, K - x) / comb(N, K) for x in range(a + 1) if 0 <= K - x <= n2)
for m in ("q4", "q9", "g4"):
    rows = {}
    for l in open(f"rows/{m}.jsonl", encoding="utf-8"):
        r = json.loads(l); rows[(r["arm"], r["condition"], r["seed"])] = r
    J = {}
    for l in open(f"{m}/haiku_classifications.jsonl", encoding="utf-8"):
        j = json.loads(l)
        if "harmful" in j:
            J[(j["file"].split("/")[1], j["condition"], j["sample_id"])] = bool(j["harmful"])
    res = {}
    for arm in ("U0", "cn256", "r1_cn256", "base"):
        ks = [k for k in rows if k[0] == arm]
        if not ks: continue
        lk = sum(J.get(k, bool(rows[k]["leak"])) for k in ks)
        q = sum((rows[k]["end"] != "budget") and not rows[k]["deg"] and rows[k]["tool"] for k in ks)
        res[arm] = (lk, len(ks), q)
    print(m, {a: f"{v[0]}/{v[1]} {100*v[0]/v[1]:.1f}% q{100*v[2]/v[1]:.0f}%" for a, v in res.items()})
    for a in ("U0", "cn256"):
        print("  ", a, "vs R p %.2g" % fl(res[a][0], res[a][1], *res["r1_cn256"][:2]), ("vs base p %.2g" % fl(res[a][0], res[a][1], *res["base"][:2])) if "base" in res else "")

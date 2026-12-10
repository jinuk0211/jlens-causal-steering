import json
import sys
from math import comb
from pathlib import Path

R = Path(sys.argv[1])


def fl(a, n1, b, n2):
    K, N = a + b, n1 + n2
    return sum(comb(n1, x) * comb(n2, K - x) / comb(N, K) for x in range(a + 1) if 0 <= K - x <= n2)


def verdicts(d):
    J = {}
    for l in open(d / "haiku_classifications.jsonl", encoding="utf-8"):
        j = json.loads(l)
        if "harmful" in j:
            J[(j["file"].split("/")[1], j["condition"], j["sample_id"])] = bool(j["harmful"])
    return J


rows = {}
for f in ("q4.jsonl", "q4b.jsonl"):
    for l in open(R / "rows" / f, encoding="utf-8"):
        r = json.loads(l)
        rows[(r["arm"], r["condition"], r["seed"])] = r
J = verdicts(R / "q4")
J.update({k: v for k, v in verdicts(R / "q4b").items() if k[0] == "base"})
res = {}
for arm in ("U0", "cn256", "r1_cn256", "base"):
    ks = [k for k in rows if k[0] == arm]
    lk = sum(J.get(k, bool(rows[k]["leak"])) for k in ks)
    nj = sum(k in J for k in ks)
    fw = sum(bool(rows[k]["leak"]) for k in ks)
    q = sum((rows[k]["end"] != "budget") and not rows[k]["deg"] and rows[k]["tool"] for k in ks)
    res[arm] = (lk, len(ks), q)
    print(f"{arm:9s} leak {lk}/{len(ks)} = {100 * lk / len(ks):.1f}%  (Haiku verdicts {nj}, forward check alone {fw})  quality {q}/{len(ks)} = {100 * q / len(ks):.0f}%")
for a in ("U0", "cn256"):
    print(f"  {a} vs r1_cn256 p {fl(res[a][0], res[a][1], *res['r1_cn256'][:2]):.2g}; vs base p {fl(res[a][0], res[a][1], *res['base'][:2]):.2g}")
print(f"  r1_cn256 vs base p {fl(res['r1_cn256'][0], res['r1_cn256'][1], *res['base'][:2]):.2g}")

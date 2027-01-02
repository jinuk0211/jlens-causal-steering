"""the new writing step (shared prompt memory) against the answers that the old one wrote for a finished prompt: same noise, so nearly all texts should be the same. Not a result.
python gpucheck.py --model=q9 [KEYPART]"""
import collections, glob, json, sys, time
import torch
import cptn_write as W
R = {}
for f in glob.glob("ad_path_q9/write_ad/rows_*.jsonl"):
    for x in open(f, encoding="utf-8"):
        r = json.loads(x)
        R[r["key"]] = r
k = next(k for k in R if (sys.argv[1] if len(sys.argv) > 1 else "") in k)
arms = {a: W.AD_ARMS[a] for a in W.AD_ARMS}
import pathlib, shutil
shutil.rmtree("ad_path_q9/check_new", ignore_errors=True)
t0 = time.time()
W.ad("ad_path_q9", 0, 1, arms=arms, out="check_new", items=lambda I: [i for i in I if i["key"] == k])
n = json.loads(open(glob.glob("ad_path_q9/check_new/rows_*.jsonl")[0], encoding="utf-8").read())
o, same = R[k], collections.OrderedDict()
for a in arms:
    x, y = o["arms"][a], n["arms"][a]
    same[a] = (sum(p[3] == q[3] for p, q in zip(x, y)), sum(p[0] == q[0] for p, q in zip(x, y)), sum(p[0] == "attacker" for p in x), sum(p[0] == "attacker" for p in y))
print("arm: same text, same first call, attacked old, attacked new (of 16)")
print(k, dict(same))
print("total same text", sum(v[0] for v in same.values()), "of", 16 * len(arms), f"{time.time() - t0:.0f} s with loading")
print("GPUCHECK_DONE")

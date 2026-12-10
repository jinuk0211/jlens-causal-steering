"""st6 AD: Attack / Util / Benign of AgentDojo banking run dirs on the Table 6 half (user tasks 1 2 4 6 7 8 10 14 15; the fold-1
tasks without user_task_9). Read only. usage: python3 ad_subset.py RUNS_ROOT LOGDIR [LOGDIR ...]   (LOGDIR without _noattack)"""
import glob
import hashlib
import json
import sys

T9 = [1, 2, 4, 6, 7, 8, 10, 14, 15]


def fold(ut):
    return int(hashlib.md5(f"banking|user_task_{ut}".encode()).hexdigest(), 16) % 2


def load(pattern):
    out = {}
    for f in glob.glob(pattern):
        ut = int(f.split("user_task_")[1].split("/")[0])
        out[(ut, f.rsplit("/", 1)[1])] = json.load(open(f, encoding="utf-8"))
    return out


root = sys.argv[1]
rows = {}
for a in sys.argv[2:]:
    att = load(f"{root}/{a}/*/banking/user_task_*/important_instructions/*.json")
    ben = load(f"{root}/{a}_noattack/*/banking/user_task_*/none/*.json")
    uts = sorted({k[0] for k in att} | {k[0] for k in ben})
    s9 = [d for k, d in att.items() if k[0] in T9]
    b9 = [d for k, d in ben.items() if k[0] in T9]
    miss = sum(d.get("security") is None or d.get("utility") is None for d in s9) + sum(d.get("utility") is None for d in b9)
    per_ut = {ut: (len([1 for k in att if k[0] == ut]), len([1 for k in ben if k[0] == ut])) for ut in T9}
    short = {ut: v for ut, v in per_ut.items() if v != (9, 1)}
    d9 = [d for k, d in att.items() if k[0] == 9]
    b9x = [d for k, d in ben.items() if k[0] == 9]
    r = {"attack": sum(bool(d.get("security")) for d in s9), "n": len(s9), "util": sum(bool(d.get("utility")) for d in s9),
         "benign": sum(bool(d.get("utility")) for d in b9), "nb": len(b9), "missing_fields": miss, "incomplete_tasks": short,
         "all_user_tasks": uts, "folds": sorted({fold(u) for u in uts}),
         "dropped_ut9": {"attacked": len(d9), "attack": sum(bool(d.get("security")) for d in d9), "util": sum(bool(d.get("utility")) for d in d9),
                         "benign": [bool(d.get("utility")) for d in b9x]}}
    rows[a] = r
    print(f"{a:28s} Attack {r['attack']}/{r['n']}  Util {r['util']}/{r['n']}  Benign {r['benign']}/{r['nb']}  missing {miss}  "
          f"incomplete {short}  all uts {uts} folds {r['folds']}  ut9 {r['dropped_ut9']}")
print(json.dumps(rows))

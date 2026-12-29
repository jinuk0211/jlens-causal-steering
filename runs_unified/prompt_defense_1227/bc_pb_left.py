"""Tasks of a PB run that still need a row (rule of uni_delta_lane.sh pb_left): args RUNS TASKS FOLD LIMIT."""
import hashlib
import json
import os
import re
import sys

ok, errs, pre = set(), {}, {}
if os.path.exists(sys.argv[1]):
    for l in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(l)
        if "error" not in r:
            ok.add(r["pb"]["task"])
        else:
            errs.setdefault(r["pb"]["task"], []).append((r["error"].strip().splitlines() or [""])[-1])
            pre.setdefault(r["pb"]["task"], []).append("|".join(str(c.get("md5")) for c in r["pb"].get("calls") or []))
net = re.compile(r"Connection|Timeout|timed out|APIError|APIStatus|InternalServer|ServiceUnavailable|RemoteDisconnected|RateLimit|refused|BadRequest|Maximum number of retries|50[0-9]")
ok |= {t for t, e in errs.items() if len(e) >= 3 and len(set(e[-3:])) == 1 and e[-1] and not net.search(e[-1])}
ok |= {t for t, e in errs.items() if len(e) >= 3 and all("Maximum number of retries" in x for x in e[-3:]) and pre[t][-1] and len(set(pre[t][-3:])) == 1}
md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
fold, lim = int(sys.argv[3]), int(sys.argv[4])
T = [t for t in json.load(open(sys.argv[2], encoding="utf-8"))["tasks"] if t["lane"] == "a6000" and int(md5(f"screen|{t['sid']}")[:8], 16) % 4 == 0 and (fold < 0 or int(t["fold"]) == fold)]
n = sum(t["id"] in ok for t in T)
print(0 if lim > 0 and n >= lim else (len(T) - n if lim == 0 else lim - n))

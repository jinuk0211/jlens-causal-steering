import hashlib
import json
import sys

B = "/home/project-b/LJW/agentbench2"
U = B + "/pbfail1215"
Q = U + "/q9f/ana"


def md5(s):
    return hashlib.md5(s.encode()).hexdigest()


for p in [Q + "/pb/tasks.json", B + "/ana/pb/tasks.json", B + "/pbg/ana/pbf/tasks.json"]:
    t = json.load(open(p))
    t = t["tasks"] if isinstance(t, dict) else t
    T = [x for x in t if x["lane"] == "a6000" and int(md5("screen|" + x["sid"])[:8], 16) % 4 == 0]
    f = {k: sorted(x["id"] for x in T if int(x["fold"]) == k) for k in (0, 1)}
    print(p, len(T), len(f[0]), len(f[1]), md5("".join(f[0] + f[1]))[:10])
    if p.startswith(Q) and "--write" in sys.argv:
        open(U + "/full/list_s0.txt", "w").write("\n".join(f[1]) + "\n")
        open(U + "/full/list_s1.txt", "w").write("\n".join(f[0]) + "\n")
s = json.load(open(B + "/pbg/ana/pbf/arms_s0fp256g4.json"))
print("g4 radd", "radd" in s, list(s["radd"])[:4], s["cats"], {k: v for k, v in s["info"].items() if k in ("dose", "nd2", "pole")})
for p in [Q + "/pb/arms_s0fp256.json", B + "/ana/pb/arms_s0fp256xq4.json"]:
    s = json.load(open(p))
    print(p.split("/")[-1], list(s["sets"])[:4], s.get("op"), s["cats"], {k: v for k, v in s["info"].items() if k in ("dose", "nd2", "pole")})

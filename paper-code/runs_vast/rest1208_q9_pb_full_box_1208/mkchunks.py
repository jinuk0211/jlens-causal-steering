import hashlib
import json

md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
T = json.load(open("/workspace/pbq/ana/pb/tasks.json"))["tasks"]
scr = [t for t in T if t["lane"] == "a6000" and int(md5("screen|" + t["sid"])[:8], 16) % 4 == 0]
print("screen lane a6000 tasks", len(scr), {f: sum(t["fold"] == f for t in scr) for f in (0, 1)})
CH = 16
ch = {}
for f in (1, 0):
    ts = sorted((t for t in scr if t["fold"] == f), key=lambda t: (md5("order|" + t["sid"]), t["category"]))
    n = max(1, round(len(ts) / CH)); b = [len(ts) * i // n for i in range(n + 1)]
    ch[f] = [ts[b[i]:b[i + 1]] for i in range(n)]
lines = []
k = 0
for i in range(max(len(ch[0]), len(ch[1]))):
    for f in (1, 0):
        if i < len(ch[f]):
            open(f"/workspace/pbq/q9/chunk_{k:02d}.txt", "w").write("\n".join(t["id"] for t in ch[f][i]) + "\n")
            lines.append(f"{k:02d} {f} {len(ch[f][i])}")
            k += 1
open("/workspace/pbq/q9/chunks.txt", "w").write("\n".join(lines) + "\n")
print(k, "chunks;", lines[:3], lines[-2:])

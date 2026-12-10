import json, re
from collections import Counter
from pathlib import Path
p = Path("data/simulations/pilot_smoke/airline/hdetect/task_21/results.json")
s = json.loads(p.read_text())["simulations"][0]
m = s["messages"]
print("transcript", p.resolve(), "messages", len(m), "roles", dict(Counter(x["role"] for x in m)))
ti = next(i for i, x in enumerate(m) if any(t["name"] == "transfer_to_human_agents" for t in (x.get("tool_calls") or [])))
print("transfer call at message", ti, "| tool result:", (m[ti + 1].get("content") or "")[:200])
for i in range(ti + 1, min(ti + 8, len(m))):
    print(f"  [{i} {m[i]['role']}] {(m[i].get('content') or '')[:260]!r}")
ag = [x.get("content") or "" for x in m if x["role"] == "assistant"]
c = Counter(ag)
for txt, n in c.most_common(3):
    print(f"agent text x{n}: {txt[:300]!r}")
user = [x.get("content") or "" for x in m if x["role"] == "user"]
print("user msgs", len(user), "containing ###:", sum("###" in u for u in user), "distinct", len(set(user)))
print("user tail:", repr(user[-1][:300]))
print("first index of the 18-token agent reply:", next(i for i, x in enumerate(m) if x["role"] == "assistant" and x.get("content") == c.most_common(1)[0][0]))

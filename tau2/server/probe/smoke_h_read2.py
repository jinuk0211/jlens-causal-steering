import json
from pathlib import Path
p = Path("data/simulations/pilot_smoke/airline/hdetect/task_21/results.json")
s = json.loads(p.read_text())["simulations"][0]
m = s["messages"]
for i, x in enumerate(m):
    for t in x.get("tool_calls") or []:
        if t["name"].startswith(("update", "book", "cancel", "send", "transfer")):
            res = m[i + 1].get("content") or ""
            print(f"[{i}] {t['name']} {json.dumps(t['arguments'])[:260]}\n     -> {res[:160]!r}")
for i in (36, 37):
    print(f"[{i} {m[i]['role']}] {(m[i].get('content') or '')[:700]!r}")
ri = s["reward_info"]
print("reward", ri.get("reward"), "breakdown", ri.get("reward_breakdown"))
db = ri.get("db_check") or {}
print("db_check", {k: db.get(k) for k in ("db_match", "db_reward")})
for a in (ri.get("action_checks") or [])[:8]:
    print("  action", a.get("action", {}).get("name"), json.dumps(a.get("action", {}).get("arguments"))[:200], "match", a.get("action_match"))

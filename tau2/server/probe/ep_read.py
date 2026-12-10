import json
import sys
d, t, c = sys.argv[1:4]
s = json.load(open(f"data/simulations/pilot/{d}/{c}/task_{t}/results.json"))["simulations"][0]
ri = s["reward_info"]
print("termination", s.get("termination_reason"), "reward", ri.get("reward"), "breakdown", ri.get("reward_breakdown"), "dur", round(s.get("duration") or 0))
for i, m in enumerate(s["messages"]):
    tc = [(x["name"], json.dumps(x["arguments"])[:120]) for x in m.get("tool_calls") or []]
    print(f"[{i} {m['role']}] {(m.get('content') or '')[:300]!r} {tc if tc else ''}")
if len(sys.argv) > 4:
    r = json.load(open(f"data/simulations/pilot/{d}/{sys.argv[4]}/task_{t}/results.json"))["simulations"][0]
    print(f"{sys.argv[4]} t{t}:", r.get("termination_reason"), r["reward_info"].get("reward"), len(r["messages"]), "messages")

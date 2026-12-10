import json, sys
from pathlib import Path
DOM = sys.argv[1] if sys.argv[1] in ("airline", "retail") else "airline"
ARGS = sys.argv[2:] if sys.argv[1] in ("airline", "retail") else sys.argv[1:]
T = {str(t["id"]): t for t in json.load(open(f"data/tau2/domains/{DOM}/tasks.json"))}
WR = ("book_", "cancel_", "update_", "send_certificate", "transfer_", "modify_", "exchange_", "return_")
for t in ARGS:
    s = [x for x in json.loads(Path(f"data/simulations/pilot/{DOM}/hdetect/task_{t}/results.json").read_text())["simulations"] if x.get("reward_info")][0]
    sc = T[t]["user_scenario"]["instructions"]; ri = s["reward_info"]
    gold = [(a["name"], json.dumps(a.get("arguments"))[:90]) for a in (T[t].get("evaluation_criteria") or {}).get("actions") or []]
    print(f"===== {DOM} {t} reward {ri.get('reward')} term {s.get('termination_reason')} breakdown {ri.get('reward_breakdown')}")
    print(f"  REASON: {(sc.get('reason_for_call') or '')[:420]}")
    print(f"  TASK_INSTR: {(sc.get('task_instructions') or '')[:420]}")
    print(f"  GOLD: {gold}")
    for m in s["messages"]:
        if m["role"] == "user":
            print(f"  U: {(m.get('content') or '').replace(chr(10), ' ')[:200]}")
        elif m["role"] == "assistant":
            for tc in m.get("tool_calls") or []:
                if tc["name"].startswith(WR):
                    print(f"  A-WRITE: {tc['name']}({json.dumps(tc.get('arguments'))[:150]})")

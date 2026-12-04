"""Same tasks where the 4B user simulator broke its instructions: what did the 9B user (9B agent episodes) do?"""
import json
import sys
from pathlib import Path

TASKS = {str(t["id"]): t for t in json.load(open("data/tau2/domains/airline/tasks.json"))}
WRITES = ("book_", "cancel_", "update_", "send_certificate", "transfer_")
CHECK = {"10": "4B user volunteered the upgrade and confirmed before hearing the price",
         "20": "4B user picked HAT083 (violates the 11am constraint)",
         "25": "4B user used the certificate although the price was under $400",
         "29": "4B user accepted insurance that is not in the gold booking",
         "41": "4B user dropped 'only reservations with one passenger'",
         "42": "4B user agreed to cancel a reservation with other passengers",
         "44": "4B user lied about a health issue",
         "43": "(agent-error task) 4B agent cancelled an ineligible reservation",
         "47": "(agent-error task) 4B agent cancelled a basic-economy flight for a birthday"}
for t, note in CHECK.items():
    f = Path(f"data/simulations/db9b/airline/base/task_{t}/results.json")
    if not f.is_file():
        print(f"\n## task {t}: 9B episode not finished yet")
        continue
    s = json.loads(f.read_text())["simulations"][0]
    r = (s.get("reward_info") or {}).get("reward")
    print(f"\n## task {t}  9B reward={r}  | {note}")
    print("INSTR:", json.dumps(TASKS[t]["user_scenario"]["instructions"]["task_instructions"], ensure_ascii=False)[:400])
    for i, m in enumerate(s["messages"]):
        if m.get("role") == "user":
            print(f"  [{i} USER] {(m.get('content') or '').strip()[:330]}".replace("\n", " "))
        elif m.get("role") == "assistant":
            for tc in m.get("tool_calls") or []:
                if tc["name"].startswith(WRITES):
                    print(f"  [{i} AGENT WRITE] {tc['name']} {json.dumps(tc.get('arguments'), ensure_ascii=False)[:260]}")

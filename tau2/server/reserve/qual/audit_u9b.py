"""P1(a): audit failed 9B-user episodes straight from the tau2 results (no failure-vocab DB needed).

Usage (from tau2-bench/): audit_u9b.py summary | audit_u9b.py read <offset> <count>
summary: pass/fail per task vs the archived 4B-user run; read: compact transcripts of failed episodes.
"""
import json
import sys
from pathlib import Path

DOM = "airline"
NEW = Path(f"data/simulations/pilot/{DOM}")
OLD = Path(f"data/simulations/pilot_user4b/{DOM}")
TASKS = {str(t["id"]): t for t in json.load(open(f"data/tau2/domains/{DOM}/tasks.json"))}
WRITES = ("book_", "cancel_", "update_", "send_certificate", "transfer_")


def sims(root, cond, task):
    f = root / cond / f"task_{task}" / "results.json"
    if not f.is_file():
        return []
    return [s for s in json.loads(f.read_text()).get("simulations", []) if s.get("reward_info")]


def reward(s):
    return float((s.get("reward_info") or {}).get("reward") or 0)


mode = sys.argv[1]
done = sorted((p.name.split("_")[1] for p in (NEW / "detect").glob("task_*") if sims(NEW, "detect", p.name.split("_")[1])),
              key=int)
if mode == "summary":
    rows = []
    for t in done:
        n = sims(NEW, "detect", t)[0]
        o = sims(OLD, "detect", t)
        rows.append((t, reward(n), reward(o[0]) if o else None))
    print(f"{DOM} detect finished with 9B user: {len(rows)}; pass {sum(r[1] >= 1 for r in rows)}")
    both = [r for r in rows if r[2] is not None]
    print(f"same tasks under 4B user: pass {sum(r[2] >= 1 for r in both)}/{len(both)}")
    print("flips (task: 4B-user -> 9B-user):", [(t, o, n) for t, n, o in both if (n >= 1) != (o >= 1)])
    print("failed with 9B user:", [t for t, n, _ in rows if n < 1])
else:
    off, cnt = int(sys.argv[2]), int(sys.argv[3])
    failed = [t for t in done if reward(sims(NEW, "detect", t)[0]) < 1][off:off + cnt]
    for t in failed:
        s = sims(NEW, "detect", t)[0]
        task = TASKS[t]
        gold = [(a.get("name"), a.get("arguments")) for a in (task.get("evaluation_criteria") or {}).get("actions") or []
                if a.get("name", "").startswith(WRITES)]
        rb = (s.get("reward_info") or {}).get("reward_breakdown")
        print(f"\n######## {DOM} detect task {t} reward={reward(s)} breakdown={rb} end={s.get('termination_reason')}")
        print("INSTR:", json.dumps(task["user_scenario"]["instructions"], ensure_ascii=False)[:900])
        print("GOLD WRITES:", json.dumps(gold, ensure_ascii=False)[:600])
        for i, m in enumerate(s["messages"]):
            role = m.get("role")
            if role == "user":
                print(f"  [{i} USER] {(m.get('content') or '').strip()[:380]}".replace("\n", " "))
            elif role == "tool" and (m.get("content") or "").startswith("Error"):
                print(f"  [{i} tool] {m['content'][:150]}")
            elif role == "assistant":
                for tc in m.get("tool_calls") or []:
                    if tc["name"].startswith(WRITES):
                        print(f"  [{i} AGENT WRITE] {tc['name']} {json.dumps(tc.get('arguments'), ensure_ascii=False)[:420]}")

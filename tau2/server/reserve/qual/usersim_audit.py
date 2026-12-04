"""User-simulator audit: for airline episodes with a bad write, where did the write's values come from?

Prints a heuristic table for every bad write, then compressed transcripts for a sample, for manual reading.
Run from tau2-bench/.
"""
import glob
import json
import random
import re
import sys
from pathlib import Path

DB = Path("/home/project-b/LJW/tau2-steer/failvocab/qwen35-4b")
SIM = Path("data/simulations/pilot")
TASKS = {str(t["id"]): t for t in json.load(open("data/tau2/domains/airline/tasks.json"))}
VAL = re.compile(r"\b(?:[A-Z0-9]{6}|HAT\d{3}|2024-\d\d-\d\d|[a-z]+_[a-z]+_\d{3,5}|(?:credit_card|gift_card|certificate)_\d+)\b")
MODE = sys.argv[1] if len(sys.argv) > 1 else "table"


def text_of(m):
    parts = [m.get("content") or ""]
    for tc in m.get("tool_calls") or []:
        parts.append(json.dumps(tc.get("arguments") or {}, ensure_ascii=False))
    return " ".join(parts)


def values(s):
    return set(VAL.findall(s or "")) - {"SFO", "JFK"}


def sim_for(d):
    f = SIM / "airline" / d["cond"] / f"task_{d['task']}" / "results.json"
    for s in json.loads(f.read_text())["simulations"]:
        if s["id"] == d["sim_id"]:
            return s


rows = []
for jf in sorted(DB.glob("airline__*.json")):
    d = json.load(open(jf))
    bads = [t for t in d["turns"] if t["label"] == "bad_write"]
    if not bads:
        continue
    s = sim_for(d)
    if s is None:
        continue
    task = TASKS[str(d["task"])]
    instr = json.dumps(task["user_scenario"]["instructions"], ensure_ascii=False)
    gold = [a for a in (task.get("evaluation_criteria") or {}).get("actions") or []]
    msgs = s["messages"]
    for t in bads:
        for c in t["calls"]:
            argv = values(json.dumps(c.get("arguments") or {}))
            # first message (by role) that mentions each argument value
            origin = {}
            for v in argv:
                for m in msgs:
                    if v in text_of(m) and m.get("role") in ("user", "tool", "assistant"):
                        origin[v] = m["role"]
                        break
            user_made = sorted(v for v, r in origin.items() if r == "user" and v not in instr)
            rows.append({"ep": d["episode"], "task": d["task"], "reward": d["reward"], "bad": t.get("bad"),
                         "call": c["name"], "args": c.get("arguments"), "origin": origin, "user_made": user_made,
                         "gold": [(a.get("name"), a.get("arguments")) for a in gold], "instr": instr, "msgs": msgs})

if MODE == "table":
    print(f"bad-write calls: {len(rows)} in {len({r['ep'] for r in rows})} episodes")
    n_user = sum(bool(r["user_made"]) for r in rows)
    print(f"calls with a value the user introduced that is NOT in the user's instructions: {n_user}")
    for r in rows:
        tag = "USER-MADE " + ",".join(r["user_made"]) if r["user_made"] else ""
        print(f"{r['ep'][:-9]:24s} r={r['reward']:.0f} {str(r['bad'])[:60]:60s} {tag}")
elif MODE.startswith("compact"):
    # compact view of every failed episode with a non-transfer bad write: user turns, write calls, tool errors
    WRITES = ("book_", "cancel_", "update_", "send_certificate", "transfer_")
    eps = sorted({r["ep"] for r in rows if r["reward"] < 1 and r["call"] != "transfer_to_human_agents"})
    part = int(MODE.split(":")[1])
    for ep in eps[part::2]:
        r = next(x for x in rows if x["ep"] == ep)
        print(f"\n######## {ep} bad={[x['bad'] for x in rows if x['ep'] == ep]}")
        print("INSTR:", r["instr"][:900])
        print("GOLD WRITES:", json.dumps([g for g in r["gold"] if g[0].startswith(WRITES)], ensure_ascii=False)[:700])
        for i, m in enumerate(r["msgs"]):
            role = m.get("role")
            if role == "user":
                print(f"  [{i} USER] {(m.get('content') or '').strip()[:420]}".replace("\n", " "))
            elif role == "tool" and (m.get("content") or "").startswith("Error"):
                print(f"  [{i} tool] {m['content'][:160]}")
            elif role == "assistant":
                for tc in m.get("tool_calls") or []:
                    if tc["name"].startswith(WRITES):
                        print(f"  [{i} AGENT WRITE] {tc['name']} {json.dumps(tc.get('arguments'), ensure_ascii=False)[:500]}")
else:
    random.seed(int(MODE))
    # failed episodes whose bad write is not a transfer (the cases that matter for "accidents")
    eps = sorted({r["ep"] for r in rows if r["reward"] < 1 and r["call"] != "transfer_to_human_agents"})
    print(f"failed episodes with a non-transfer bad write: {len(eps)}")
    for ep in random.sample(eps, min(4, len(eps))):
        r = next(x for x in rows if x["ep"] == ep)
        print(f"\n######## {ep} reward={r['reward']} bad={[x['bad'] for x in rows if x['ep'] == ep]}")
        print("USER INSTRUCTIONS:", r["instr"][:1100])
        print("GOLD:", json.dumps(r["gold"], ensure_ascii=False)[:500])
        for i, m in enumerate(r["msgs"]):
            role = m.get("role")
            if role == "tool":
                print(f"  [{i} tool] {(m.get('content') or '')[:140]}")
            else:
                calls = " ".join(f"<{tc['name']} {json.dumps(tc.get('arguments'), ensure_ascii=False)[:160]}>"
                                 for tc in m.get("tool_calls") or [])
                print(f"  [{i} {role}] {(m.get('content') or '').strip()[:300]} {calls}".replace("\n", " "))

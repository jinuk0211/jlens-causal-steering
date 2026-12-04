"""H2: audit hdetect episodes (Claude Haiku user). Run from tau2-bench/.

Usage: h2_audit.py summary | h2_audit.py read <domain> <offset> <count>
summary: pass rate per domain vs the 9B-user and 4B-user detect runs on the same tasks, failure modes, airline oracle labels.
read: compact transcripts of failed hdetect episodes for manual agent-vs-user attribution.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path("data/simulations/pilot")
OLD4 = Path("data/simulations/pilot_user4b")
sys_argv = sys.argv
sys.argv = ["oracle", "data/simulations/pilot"]
exec(open("/home/project-b/LJW/tau2-steer/reserve/qual/oracle.py").read().split("root = Path")[0])
sys.argv = sys_argv


def tasks(dom):
    return {str(t["id"]): t for t in json.load(open(f"data/tau2/domains/{dom}/tasks.json"))}


def sims(root, dom, cond, task):
    f = root / dom / cond / f"task_{task}" / "results.json"
    if not f.is_file():
        return []
    return [s for s in json.loads(f.read_text()).get("simulations", []) if s.get("reward_info")]


def reward(s):
    return float((s.get("reward_info") or {}).get("reward") or 0)


def done(dom):
    return sorted((p.name.split("_")[1] for p in (ROOT / dom / "hdetect").glob("task_*")
                   if sims(ROOT, dom, "hdetect", p.name.split("_")[1])), key=int)


def user_token(s):
    u = [m for m in s["messages"] if m["role"] == "user"]
    c = (u[-1].get("content") or "") if u else ""
    for t in ("TRANSFER", "OUT-OF-SCOPE", "STOP"):
        if f"###{t}###" in c:
            return t
    return None


def calls(s):
    return [tc for m in s["messages"] if m["role"] == "assistant" for tc in (m.get("tool_calls") or [])]


def gold_names(task):
    return [a["name"] for a in ((task.get("evaluation_criteria") or {}).get("actions") or [])]


def n_errors(s):
    return sum(1 for m in s["messages"] if m["role"] == "tool" and m.get("error"))


def mode_of(s, task):
    term = s.get("termination_reason")
    transferred = any(tc["name"] == "transfer_to_human_agents" for tc in calls(s))
    gold_t = "transfer_to_human_agents" in gold_names(task)
    if term == "too_many_errors":
        return "agent_tool_error_loop"
    if term == "max_steps":
        return "max_steps"
    if transferred and not gold_t:
        return "agent_unneeded_transfer"
    if user_token(s) == "OUT-OF-SCOPE":
        return "user_out_of_scope"
    if user_token(s) == "TRANSFER" and not transferred:
        return "user_transfer_without_tool"
    return "wrong_end_state"


if sys.argv[1] == "summary":
    for dom in ("airline", "retail"):
        T = tasks(dom)
        ids = done(dom)
        rows = []
        for t in ids:
            s = sims(ROOT, dom, "hdetect", t)[0]
            o9 = sims(ROOT, dom, "detect", t)
            o4 = sims(OLD4, dom, "detect", t)
            rows.append({"t": t, "r": reward(s), "r9": reward(o9[0]) if o9 else None, "r4": reward(o4[0]) if o4 else None,
                         "mode": None if reward(s) >= 1 else mode_of(s, T[t]), "s": s})
        n = len(rows)
        print(f"== {dom}: hdetect {n} done, pass {sum(r['r'] >= 1 for r in rows)}/{n}")
        b9 = [r for r in rows if r["r9"] is not None]
        print(f"   same tasks: Haiku {sum(r['r'] >= 1 for r in b9)}/{len(b9)} vs 9B user {sum(r['r9'] >= 1 for r in b9)}/{len(b9)}")
        b4 = [r for r in rows if r["r4"] is not None]
        print(f"   same tasks: Haiku {sum(r['r'] >= 1 for r in b4)}/{len(b4)} vs 4B user {sum(r['r4'] >= 1 for r in b4)}/{len(b4)}")
        print("   flips vs 9B (task, 9B -> Haiku):", [(r["t"], r["r9"], r["r"]) for r in b9 if (r["r"] >= 1) != (r["r9"] >= 1)])
        print("   failure modes:", dict(Counter(r["mode"] for r in rows if r["mode"])))
        tr = [r for r in rows if any(tc["name"] == "transfer_to_human_agents" for tc in calls(r["s"]))]
        need = [r for r in tr if "transfer_to_human_agents" in gold_names(T[r["t"]])]
        print(f"   agent transfers: {len(tr)}/{n} episodes, gold needs transfer in {len(need)}")
        print(f"   tool errors per episode: {sum(n_errors(r['s']) for r in rows) / max(n, 1):.2f}")
        if dom == "airline":
            v = [(r["t"], e["type"], r["r"]) for r in rows for e in label_episode(r["s"], r["t"])]
            print(f"   oracle violations: {len(v)} in {len({x[0] for x in v})} episodes: {v}")
        by = {}
        for r in rows:
            if r["mode"]:
                by.setdefault(r["mode"], []).append(r["t"])
        for k, v in sorted(by.items()):
            print(f"   {k}: {v}")
elif sys.argv[1] == "read":
    dom, off, cnt = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    T = tasks(dom)
    fails = [t for t in done(dom) if reward(sims(ROOT, dom, "hdetect", t)[0]) < 1]
    for t in fails[off:off + cnt]:
        s = sims(ROOT, dom, "hdetect", t)[0]
        sc = T[t]["user_scenario"]["instructions"]
        print(f"===== {dom} task {t}  mode {mode_of(s, T[t])}  term {s.get('termination_reason')}  gold {gold_names(T[t])}")
        print(f"  REASON: {sc.get('reason_for_call')}\n  KNOWN: {sc.get('known_info')}  UNKNOWN: {sc.get('unknown_info')}"
              f"\n  TASK_INSTR: {sc.get('task_instructions')}")
        for m in s["messages"]:
            c = (m.get("content") or "").replace("\n", " ")
            if m["role"] == "tool":
                if m.get("error"):
                    print(f"    TOOL-ERR {c[:140]}")
                continue
            tc = "; ".join(f"{x['name']}({json.dumps(x.get('arguments'))[:110]})" for x in (m.get("tool_calls") or []))
            print(f"  {m['role'][:4].upper()}: {c[:260]}{('  [' + tc + ']') if tc else ''}")

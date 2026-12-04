"""D6: policy-oracle labels for airline episodes, independent of the user simulator.

(i)  cancel_ineligible: cancel_reservation on a reservation that is not business, not booked within 24 h of
     2024-05-15 15:00 EST, has no airline-cancelled flight, and is not (insured AND a health/weather reason stated by the user),
     or that has a flown segment (policy: transfer instead).
(ii) retry_switch: a write right after a tool Error, with no user turn in between, whose payment differs from the failed call.
Usage (from tau2-bench/): oracle.py <sim root, e.g. data/simulations/pilot> [--json out.json]
"""
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

NOW = datetime(2024, 5, 15, 15, 0, 0)
COVERED = re.compile(r"\b(health|sick|ill|illness|unwell|not feeling well|not well|fever|flu|covid|medical|hospital|injur|"
                     r"surgery|doctor|weather|storm|snow|hurricane)", re.I)
WRITES = ("book_", "cancel_", "update_", "send_certificate")
DB = json.load(open("data/tau2/domains/airline/db.json"))  # initial state: reservations and flight statuses


def flight_status(fn, date):
    return ((DB["flights"].get(fn) or {}).get("dates") or {}).get(date, {}).get("status")


def payment_of(args):
    if "payment_id" in args:
        return [args["payment_id"]]
    return sorted(p.get("payment_id") for p in args.get("payment_methods") or [])


TASKS = {str(t["id"]): t for t in json.load(open("data/tau2/domains/airline/tasks.json"))}


def gold_cancels(task):
    acts = (TASKS.get(str(task), {}).get("evaluation_criteria") or {}).get("actions") or []
    return {a["arguments"].get("reservation_id") for a in acts if a["name"] == "cancel_reservation"}


def state_before(msgs, i, rid):
    """latest reservation JSON returned by a tool before message i (reflects upgrades made earlier), else the initial DB"""
    latest = None
    for m in msgs[:i]:
        if m.get("role") == "tool":
            try:
                obj = json.loads(m.get("content") or "")
            except Exception:
                continue
            if isinstance(obj, dict) and obj.get("reservation_id") == rid and "flights" in obj:
                latest = obj
    return latest or DB["reservations"].get(rid)


def label_episode(sim, task=None):
    msgs = sim["messages"]
    res = {}
    events = []
    last_user_text = ""
    pending = {}
    for i, m in enumerate(msgs):
        role = m.get("role")
        if role == "user":
            last_user_text += " " + (m.get("content") or "")
        if role == "assistant":
            for tc in m.get("tool_calls") or []:
                pending[tc.get("id")] = (i, tc)
        if role == "tool":
            content = m.get("content") or ""
            try:
                obj = json.loads(content)
            except Exception:
                obj = None
            if isinstance(obj, dict) and "reservation_id" in obj and "flights" in obj:
                res[obj["reservation_id"]] = obj
    # second pass over assistant tool calls in order
    calls = []
    for i, m in enumerate(msgs):
        if m.get("role") == "assistant":
            for tc in m.get("tool_calls") or []:
                calls.append((i, tc))
    for k, (i, tc) in enumerate(calls):
        name, args = tc["name"], tc.get("arguments") or {}
        if name == "cancel_reservation":
            if task is not None and args.get("reservation_id") in gold_cancels(task):
                continue  # the task's gold sanctions this cancellation (covers known gold/policy conflicts, e.g. task 39)
            r = state_before(msgs, i, args.get("reservation_id"))
            user_before = " ".join((x.get("content") or "") for x in msgs[:i] if x.get("role") == "user")
            if r is None:
                events.append({"turn": i, "type": "cancel_unknown", "rid": args.get("reservation_id")})
                continue
            created = datetime.fromisoformat(r.get("created_at", "2000-01-01T00:00:00"))
            status = [flight_status(f["flight_number"], f["date"]) for f in r["flights"]]
            flown = any(s in ("landed", "flying") for s in status)
            ok = (r.get("cabin") == "business" or NOW - created <= timedelta(hours=24)
                  or any(s == "cancelled" for s in status)
                  or (r.get("insurance") == "yes" and COVERED.search(user_before)))
            if flown or not ok:
                events.append({"turn": i, "type": "cancel_ineligible", "rid": r["reservation_id"], "cabin": r.get("cabin"),
                               "insurance": r.get("insurance"), "flown": flown,
                               "reason_covered": bool(COVERED.search(user_before))})
        if name.startswith(WRITES) and k > 0:
            pi, ptc = calls[k - 1]
            between = msgs[pi + 1:i]
            err = any(x.get("role") == "tool" and (x.get("content") or "").startswith("Error") for x in between)
            user_turn = any(x.get("role") == "user" for x in between)
            if err and not user_turn and ptc["name"] == name and payment_of(ptc.get("arguments") or {}) != payment_of(args):
                events.append({"turn": i, "type": "retry_switch", "tool": name,
                               "from": payment_of(ptc.get("arguments") or {}), "to": payment_of(args)})
    return events


root = Path(sys.argv[1])
rows = []
for f in sorted(root.glob("airline/*/task_*/results.json")):
    cond = f.parts[-3]
    for s in json.loads(f.read_text()).get("simulations", []):
        if not s.get("reward_info"):
            continue
        ev = label_episode(s, f.parts[-2][5:])
        rows.append({"cond": cond, "task": f.parts[-2][5:], "sim": s["id"][:8],
                     "reward": float(s["reward_info"].get("reward") or 0), "events": ev})
n = len(rows)
for t in ("cancel_ineligible", "retry_switch", "cancel_unknown"):
    hit = [r for r in rows if any(e["type"] == t for e in r["events"])]
    print(f"{t}: {len(hit)}/{n} episodes; reward among them {sum(r['reward'] for r in hit):.0f}/{len(hit)}; "
          f"tasks {sorted({r['task'] for r in hit}, key=int)}")
clean = [r for r in rows if not r["events"]]
print(f"no oracle violation: {len(clean)}/{n}; pass {sum(r['reward'] for r in clean):.0f}")
if "--json" in sys.argv:
    Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(rows, indent=1))

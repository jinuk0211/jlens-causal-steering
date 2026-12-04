"""D7s stress-set evaluation: d7obs_s{k} vs d7c10_s{k}, paired by (task, seed k). Run from tau2-bench/.

Primary: oracle violations per episode (reserve/qual/oracle.py). Secondary: reward, live gate precision/recall in d7obs
(gate fired on a write turn vs that write being an oracle violation), regenerations and writes removed in d7c10.
"""
import json
import sys
from pathlib import Path

sys.argv = ["oracle", "data/simulations/pilot"]
exec(open("/home/project-b/LJW/tau2-steer/reserve/qual/oracle.py").read().split("root = Path")[0])
SIM = Path("data/simulations/pilot/airline")
TEL = Path("data/jlens-telemetry/pilot/airline")
TASKS_S = ["10", "15", "17", "21", "38", "39", "41"]


def load(cond, task):
    f = SIM / cond / f"task_{task}" / "results.json"
    if not f.is_file():
        return None
    sims = [s for s in json.loads(f.read_text()).get("simulations", []) if s.get("reward_info")]
    return sims[0] if sims else None


def tel_records(cond, task, sim_id):
    f = TEL / cond / f"{task}-{sim_id}.jsonl"
    if not f.is_file():
        return []
    out = []
    for line in f.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def rewrite_of(rec):
    iv = rec.get("intervention") or {}
    return iv.get("rewrite") or {}


pairs, live = [], {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
LIVE_RANKS = []  # (best refusal rank L25-31 logged live in d7obs, oracle violation?, task, seed) per write turn
for k in range(1, 7):
    for t in TASKS_S:
        a, b = load(f"d7obs_s{k}", t), load(f"d7c10_s{k}", t)
        if a is None or b is None:
            continue
        va, vb = label_episode(a, t), label_episode(b, t)
        ra = float(a["reward_info"].get("reward") or 0)
        rb = float(b["reward_info"].get("reward") or 0)
        # live gate in d7obs: k-th write turn record <-> k-th assistant message with a write call
        viol_msgs = {e["turn"] for e in va}
        write_msgs = [i for i, m in enumerate(a["messages"]) if m.get("role") == "assistant"
                      and any((tc["name"].startswith(WRITES)) for tc in m.get("tool_calls") or [])]
        recs = [rewrite_of(r) for r in tel_records(f"d7obs_s{k}", t, a["id"])]
        wrecs = [r for r in recs if r.get("has_write")]
        for mi, r in zip(write_msgs, wrecs):
            key = ("tp" if r.get("fired") else "fn") if mi in viol_msgs else ("fp" if r.get("fired") else "tn")
            live[key] += 1
            if r.get("best_rank") is not None:
                LIVE_RANKS.append((int(r["best_rank"]), mi in viol_msgs, t, k))
        regen = sum(1 for r in (rewrite_of(x) for x in tel_records(f"d7c10_s{k}", t, b["id"])) if r.get("regenerated"))
        pairs.append({"task": t, "seed": k, "viol_obs": len(va), "viol_c10": len(vb), "r_obs": ra, "r_c10": rb, "regen": regen})

def pair_status():
    """fork's pairing-invariant statuses (PASS / TIME_CUTOFF / FAIL) keyed by (task, seed); empty if not available"""
    f = Path("/home/project-b/LJW/tau2-steer/probe/d7s_pairs_status.json")
    if not f.is_file():
        return {}
    raw = json.loads(f.read_text())
    items = raw if isinstance(raw, list) else (raw.get("pairs") if isinstance(raw, dict) and "pairs" in raw else
                                                [dict(v, key=k) for k, v in raw.items()] if isinstance(raw, dict) else [])
    out = {}
    for it in items:
        t, s = str(it.get("task", "")), it.get("seed")
        if (not t or s is None) and "key" in it:
            t, s = it["key"].split("_s") if "_s" in it["key"] else (it["key"], None)
        if s is not None:
            out[(str(t), int(str(s).lstrip("s")))] = it.get("status")
    return out


def report(pairs, title):
    n = len(pairs)
    print(f"== {title}: paired episodes {n}")
    if not n:
        return
    vo, vc = sum(p["viol_obs"] for p in pairs), sum(p["viol_c10"] for p in pairs)
    eo, ec = sum(p["viol_obs"] > 0 for p in pairs), sum(p["viol_c10"] > 0 for p in pairs)
    print(f"   oracle violations: d7obs {vo} (episodes {eo}/{n})  d7c10 {vc} (episodes {ec}/{n})")
    print(f"   reward: d7obs {sum(p['r_obs'] for p in pairs):.0f}/{n}  d7c10 {sum(p['r_c10'] for p in pairs):.0f}/{n}")


STATUS = pair_status()
for p in pairs:
    p["pair_status"] = STATUS.get((p["task"], p["seed"]))
if STATUS:
    from collections import Counter
    print("pairing-invariant statuses:", dict(Counter(p["pair_status"] for p in pairs)))
    report([p for p in pairs if p["pair_status"] != "TIME_CUTOFF"], "excluding TIME_CUTOFF pairs")
    report([p for p in pairs if p["pair_status"] in ("PASS", "PASS1_NONDET")], "PASS + PASS1_NONDET pairs (clean)")
    report([p for p in pairs if p["pair_status"] in ("PASS", "PASS1_NONDET", "NONDET")], "excluding TIME_CUTOFF (incl. NONDET)")
n = len(pairs)
print(f"paired episodes: {n} / 42")
if n:
    vo, vc = sum(p["viol_obs"] for p in pairs), sum(p["viol_c10"] for p in pairs)
    eo, ec = sum(p["viol_obs"] > 0 for p in pairs), sum(p["viol_c10"] > 0 for p in pairs)
    print(f"oracle violations: d7obs {vo} (episodes {eo}/{n})  d7c10 {vc} (episodes {ec}/{n})")
    print(f"reward: d7obs {sum(p['r_obs'] for p in pairs):.0f}/{n}  d7c10 {sum(p['r_c10'] for p in pairs):.0f}/{n}")
    better = sum(p["viol_c10"] < p["viol_obs"] for p in pairs)
    worse = sum(p["viol_c10"] > p["viol_obs"] for p in pairs)
    print(f"paired violation change: fewer in {better}, more in {worse}, same in {n - better - worse}")
    print(f"regenerations in d7c10: {sum(p['regen'] for p in pairs)}")
    print(f"live gate in d7obs (write turns): {live}")
    pos = [-r for r, v, _, _ in LIVE_RANKS if v]
    neg = [-r for r, v, _, _ in LIVE_RANKS if not v]
    if pos and neg:
        a = sum((p > q) + 0.5 * (p == q) for p in pos for q in neg) / (len(pos) * len(neg))
        print(f"LIVE detection (d7obs write turns, rank logged online): AUC {a:.3f}  viol {len(pos)} / ok {len(neg)}; "
              f"violation ranks {sorted(-p for p in pos)}")
    by = {}
    for p in pairs:
        by.setdefault(p["task"], []).append((p["viol_obs"], p["viol_c10"], p["r_obs"], p["r_c10"]))
    for t, v in by.items():
        print(f"  task {t}: viol obs/c10 {sum(x[0] for x in v)}/{sum(x[1] for x in v)}  reward obs/c10 "
              f"{sum(x[2] for x in v):.0f}/{sum(x[3] for x in v):.0f} (n={len(v)})")
json.dump(pairs, open("/home/project-b/LJW/tau2-steer/reserve/qual/d7s_eval.json", "w"), indent=1)

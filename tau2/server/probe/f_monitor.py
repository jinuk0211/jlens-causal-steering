"""F-run progress + degeneration monitor (read-only, CPU).  Per f_* condition in the queue: done / running / failed, reward per
domain, episodes with a 4096-token cap turn without EOS (cap), an empty agent reply (empty), a repeat loop (an 8-word n-gram
>= 3 times in one generation; rep), tool errors / calls, mean / max unit minutes (pilot/h3_runs done events).
Method checks: always-on baselines (caa, sadi, iti, austeer) must have applied_official_edits > 0 on turn 0 (NOEDIT flag
otherwise); CAST gate rate = agent turns with condition_met; MERA = positions moved / positions seen (abstention = the rest);
turn-0 input of every unit equal to f_detect's on the same task (T0DIFF flag otherwise: same user sim + cache).
Flags: CAP >= 20% (>= 10 eps); TOOLERR >= 2x f_detect on the same tasks (and >= 5 more); EMPTY / REPEAT > f_detect + 3;
NOEDIT; T0DIFF; GPUMIX (pinned conditions only: f_detect / gated J5; the six baselines are unpinned since the h-04 AMENDMENT
affinity scope); COLLAPSE = reward <= half of f_detect's on >= 8 shared tasks (f_detect >= 4).  ETA = now + max(remaining
units x per-condition mean minutes / workers, remaining full-forward minutes / 3 FF slots); .skip units are not pending.
One summary line; details to probe/<out>.json.  Run from tau2-bench/."""

import argparse
import collections
import json
import re
import statistics
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
EOS = ("<|im_end|>", "<|endoftext|>")
TOOL_BLOCK = re.compile(r"<tool_call>.*?</tool_call>", re.S)
ALWAYS_ON = ("caa", "sadi", "iti", "austeer")
UNPINNED = ("caa", "cast", "mera", "sadi", "iti", "austeer")  # h-04 AMENDMENT affinity scope: may run on either GPU
FULL_FORWARD = ("sadi", "cast", "iti")
FF_SLOTS = 3  # GPU 5: 2 full-forward slots; GPU 2: 1 (exclusive)


def method_of(cond):
    if cond == "f_detect":
        return "detect"
    return cond[2:].rpartition("_s")[0] or cond[2:]


def pinned(cond):
    return method_of(cond) not in UNPINNED


def max_word_ngram(text, n=8):
    words = TOOL_BLOCK.sub(" ", text).split()
    grams = collections.Counter(tuple(words[i:i + n]) for i in range(len(words) - n + 1))
    return max(grams.values()) if grams else 0


def stats(prefix, d, t, c):
    f = Path("data/simulations") / prefix / d / c / f"task_{t}" / "results.json"
    if not f.is_file():
        return None
    try:
        sims = [s for s in json.loads(f.read_text()).get("simulations") or [] if (s.get("reward_info") or {}).get("reward") is not None]
    except json.JSONDecodeError:
        return None
    if not sims:
        return None
    s = sims[0]
    tel = Path("data/jlens-telemetry") / prefix / d / c / f"{t}-{s['id']}.jsonl"
    recs = sorted((json.loads(x) for x in tel.open()), key=lambda r: r["turn_index"]) if tel.is_file() else []
    iv = [r.get("intervention") or {} for r in recs]
    off = [i.get("official") or {} for i in iv]
    msgs = s["messages"]
    by_id = {m.get("id"): m for m in msgs if m.get("role") == "tool"}
    calls = errors = empty = 0
    for m in msgs:
        if m.get("role") == "assistant":
            if not (m.get("content") or "").strip() and not m.get("tool_calls"):
                empty += 1
            for tc in m.get("tool_calls") or []:
                calls += 1
                r = by_id.get(tc.get("id"))
                errors += bool(r and r.get("error"))
    return {"reward": s["reward_info"]["reward"], "termination": s.get("termination_reason"), "agent_turns": len(recs),
            "cap_turns": [r["turn_index"] for r in recs if len(r["generated_ids"]) >= 4096 and not r["generated_text"].rstrip().endswith(EOS)],
            "repeat_turns": [r["turn_index"] for r in recs if max_word_ngram(r["generated_text"]) >= 3],
            "empty_replies": empty, "tool_calls": calls, "tool_errors": errors,
            "turn0_edits": int(iv[0].get("applied_official_edits") or 0) if iv else None,
            "turn0_input": recs[0]["input_ids_sha256"] if recs else None,
            "active_turns": sum(bool(i.get("active")) for i in iv),
            "cast_condition_met": sum(bool(o.get("condition_met")) for o in off),
            "mera_moved": sum(int(o.get("applied_edits") or 0) for o in off) if method_of(c) == "mera" else None,
            "mera_seen": sum(int(o.get("seen_positions") or 0) for o in off) if method_of(c) == "mera" else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="pilot")
    ap.add_argument("--queue", default=str(R / "pilot/queue.txt"))
    ap.add_argument("--claims", default=str(R / "pilot/claims"))
    ap.add_argument("--runs", default=str(R / "pilot/h3_runs"))
    ap.add_argument("--out", default="f_monitor")
    ap.add_argument("--workers", type=int, default=5)
    args = ap.parse_args()
    claims = Path(args.claims)
    units = []
    for line in Path(args.queue).read_text().splitlines():
        body = line.split("#")[0].strip()
        if body and body.split()[2].startswith("f_"):
            units.append(tuple(body.split()))
    conds = list(dict.fromkeys(u[2] for u in units))
    rows, running, failed, skipped = {}, [], [], set()
    for d, t, c in units:
        name = f"{d}_{t}_{c}"
        st = stats(args.prefix, d, t, c)
        if st is not None:
            rows[(d, t, c)] = st
        elif (claims / f"{name}.failed").exists():
            failed.append(name)
        elif (claims / f"{name}.skip").exists():
            skipped.add(name)
        elif (claims / name).is_dir():
            running.append(name)
    minutes, task_gpus, base_gpus = {}, {}, collections.Counter()
    runs = Path(args.runs)
    for d, t, c in units:
        f = runs / f"{d}_{t}_{c}.jsonl"
        if f.is_file():
            ev = [json.loads(x) for x in f.open()]
            if pinned(c):
                task_gpus.setdefault((d, t), set()).update(e["uuid"][:8] for e in ev)
            else:
                base_gpus.update(e["uuid"][:8] for e in ev if e.get("event") == "done")
            done = [e for e in ev if e.get("event") == "done"]
            if done:
                minutes.setdefault(c, []).append(float(done[-1]["minutes"]))
    parts, flags, summary = [], [], {}
    for c in conds:
        mine = {k: v for k, v in rows.items() if k[2] == c}
        n = len(mine)
        m = method_of(c)
        rew = {dom: [v["reward"] for k, v in mine.items() if k[0] == dom] for dom in ("airline", "retail")}
        cap = sum(bool(v["cap_turns"]) for v in mine.values())
        rep = sum(bool(v["repeat_turns"]) for v in mine.values())
        emp = sum(bool(v["empty_replies"]) for v in mine.values())
        err = sum(v["tool_errors"] for v in mine.values())
        calls = sum(v["tool_calls"] for v in mine.values())
        extra = ""
        if m == "cast":
            turns = sum(v["agent_turns"] for v in mine.values())
            extra = f", gate {sum(v['cast_condition_met'] for v in mine.values())}/{turns} turns"
        if m == "mera":
            seen = sum(v["mera_seen"] or 0 for v in mine.values())
            extra = f", moved {sum(v['mera_moved'] or 0 for v in mine.values())}/{seen} pos"
        if m in ALWAYS_ON:
            noedit = [f"{k[0][0]}{k[1]}" for k, v in mine.items() if v["agent_turns"] and not v["turn0_edits"]]
            if noedit:
                flags.append(f"NOEDIT {c} turn-0 edits 0 on {noedit}")
        t = minutes.get(c)
        summary[c] = {"n": n, "cap": cap, "repeat": rep, "empty": emp, "errors": err, "calls": calls,
                      "reward": {dom: f"{sum(x):.0f}/{len(x)}" for dom, x in rew.items()},
                      "minutes": [statistics.mean(t), max(t)] if t else None}
        rtxt = " ".join(f"{dom[0]} {summary[c]['reward'][dom]}" for dom in ("airline", "retail") if rew[dom])
        parts.append(f"{c[2:]} {n} ({rtxt or '-'}, cap {cap}, rep {rep}, empty {emp}, err {err}/{calls}{extra}"
                     + (f", {statistics.mean(t):.1f}/{max(t):.1f} min" if t else "") + ")")
        if n >= 10 and cap / n >= 0.2:
            flags.append(f"CAP {c} {cap}/{n}")
        if c != "f_detect":
            both = [k for k in mine if (k[0], k[1], "f_detect") in rows]
            de = sum(rows[(k[0], k[1], "f_detect")]["tool_errors"] for k in both)
            ce = sum(mine[k]["tool_errors"] for k in both)
            if ce >= 2 * de and ce - de >= 5:
                flags.append(f"TOOLERR {c} {ce} vs f_detect {de} on {len(both)} tasks")
            for key, label in (("empty_replies", "EMPTY"), ("repeat_turns", "REPEAT")):
                dn = sum(bool(rows[(k[0], k[1], "f_detect")][key]) for k in both)
                cn = sum(bool(mine[k][key]) for k in both)
                if cn > dn + 3:
                    flags.append(f"{label} {c} {cn} vs f_detect {dn} on {len(both)} tasks")
            rd = sum(rows[(k[0], k[1], "f_detect")]["reward"] for k in both)
            rc = sum(mine[k]["reward"] for k in both)
            if len(both) >= 8 and rd >= 4 and rc <= 0.5 * rd:
                flags.append(f"COLLAPSE {c} reward {rc:.0f} vs f_detect {rd:.0f} on {len(both)} tasks")
            t0 = [f"{k[0][0]}{k[1]}" for k in both if mine[k]["turn0_input"] and rows[(k[0], k[1], "f_detect")]["turn0_input"]
                  and mine[k]["turn0_input"] != rows[(k[0], k[1], "f_detect")]["turn0_input"]]
            if t0:
                flags.append(f"T0DIFF {c} {t0}")
    mixed = [f"{d}_{t}" for (d, t), g in task_gpus.items() if len(g) > 1]
    if mixed:
        flags.append(f"GPUMIX {mixed}")
    allmin = [x for v in minutes.values() for x in v]
    fallback = statistics.mean(allmin) if allmin else 5.0
    left = [u[2] for u in units if u not in rows and f"{u[0]}_{u[1]}_{u[2]}" not in failed
            and f"{u[0]}_{u[1]}_{u[2]}" not in skipped]
    est = [statistics.mean(minutes[c]) if minutes.get(c) else fallback for c in left]
    pend = sum(est)
    ff_pend = sum(m for c, m in zip(left, est) if method_of(c) in FULL_FORWARD)
    finish = time.time() + max(pend / args.workers, ff_pend / FF_SLOTS) * 60
    per_gpu = collections.Counter(next(iter(g)) for g in task_gpus.values() if len(g) == 1)
    (R / f"probe/{args.out}.json").write_text(json.dumps(
        {"summary": summary, "flags": flags, "running": running, "failed": failed,
         "rows": [{"domain": k[0], "task": k[1], "cond": k[2], **v} for k, v in rows.items()]}, indent=1))
    print(f"f done {len(rows)}/{len(units)}, running {len(running)}, failed {len(failed)}, skipped {len(skipped)}, "
          f"tasks per GPU (f_detect/pinned) {dict(per_gpu)}, baseline units per GPU {dict(base_gpus)} | "
          + " | ".join(parts) + f" | ETA {time.strftime('%m-%d %H:%M', time.localtime(finish))} ({pend / 60:.1f} worker-h left"
          f" / {args.workers} workers; full-forward {ff_pend / 60:.1f} h / {FF_SLOTS} FF slots)"
          + (f" | FLAGS {flags}" if flags else " | flags none")
          + (f" | FAILED {failed}" if failed else ""))


if __name__ == "__main__":
    main()

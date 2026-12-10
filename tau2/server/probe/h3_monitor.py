"""H3-C progress + degeneration monitor (read-only, CPU).  Per h3 condition: done / running / failed, reward per domain,
episodes with an agent turn at max_new_tokens 4096 without EOS (cap), episodes with an empty agent reply (no text and no
tool call), episodes with a repeat loop (an 8-word n-gram >= 3 times in one generation), tool errors / tool calls.
Wall time per unit (pilot/h3_runs done events): mean / max per condition; projected finish = now + max(remaining
worker-minutes / workers, GPU 5 SADI lane) at the per-condition means (SADI: the steered mean until SADI units finish;
100 SADI units assumed until they are queued); ETA_PAST_0900 when later than 11-18 09:00 (h-04).
Flags (h-04 spec): CAP = cap rate >= 20% (>= 10 episodes); TOOLERR = tool errors >= 2x h3_detect on the same finished
tasks (and >= 5 more); EMPTY / REPEAT = more such episodes than h3_detect on the same tasks (+3).  One summary line,
details to probe/<out>.json.  Run from tau2-bench/."""

import argparse
import collections
import json
import re
import statistics
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
H3 = ("h3_detect", "h3_jlens", "h3_caa", "h3_sadi", "h3_iti", "h3_austeer")
EOS = ("<|im_end|>", "<|endoftext|>")
TOOL_BLOCK = re.compile(r"<tool_call>.*?</tool_call>", re.S)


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
    recs = [json.loads(x) for x in tel.open()] if tel.is_file() else []
    cap = [r["turn_index"] for r in recs if len(r["generated_ids"]) >= 4096 and not r["generated_text"].rstrip().endswith(EOS)]
    rep = [r["turn_index"] for r in recs if max_word_ngram(r["generated_text"]) >= 3]
    steered = [r["turn_index"] for r in recs if (r.get("intervention") or {}).get("active") and c != "h3_detect"]
    msgs = s["messages"]
    by_id = {m.get("id"): m for m in msgs if m.get("role") == "tool"}
    calls = errors = 0
    empty = 0
    for i, m in enumerate(msgs):
        if m.get("role") == "assistant":
            if not (m.get("content") or "").strip() and not m.get("tool_calls"):
                empty += 1
            for tc in m.get("tool_calls") or []:
                calls += 1
                r = by_id.get(tc.get("id"))
                errors += bool(r and r.get("error"))
    return {"reward": s["reward_info"]["reward"], "termination": s.get("termination_reason"), "agent_turns": len(recs),
            "cap_turns": cap, "repeat_turns": rep, "empty_replies": empty, "tool_calls": calls, "tool_errors": errors,
            "steered_turns": steered, "minutes": round((s.get("duration") or 0) / 60, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="pilot")
    ap.add_argument("--queue", default=str(R / "pilot/queue.txt"))
    ap.add_argument("--claims", default=str(R / "pilot/claims"))
    ap.add_argument("--out", default="h3_monitor")
    ap.add_argument("--runs", default=str(R / "pilot/h3_runs"), help="per-unit run metadata (GPU UUID)")
    ap.add_argument("--workers", type=int, default=5, help="H3 workers (w1-w4 GPU 5, w5 GPU 2)")
    ap.add_argument("--gpu5-share", type=float, default=0.8, help="share of tasks (and SADI units) owned by GPU 5")
    ap.add_argument("--deadline", type=float, default=time.mktime(time.strptime("2026-11-18 09:00", "%Y-%m-%d %H:%M")),
                    help="report ETA_PAST_0900 when the projected finish is later (h-04)")
    args = ap.parse_args()
    claims = Path(args.claims)
    units = []
    for line in Path(args.queue).read_text().splitlines():
        line = line.split("#")[0].strip()
        if line and line.split()[2] in H3:
            units.append(tuple(line.split()))
    rows, running, failed = {}, [], []
    for d, t, c in units:
        name = f"{d}_{t}_{c}"
        st = stats(args.prefix, d, t, c)
        if st is not None:
            rows[(d, t, c)] = st
        elif (claims / f"{name}.failed").exists():
            failed.append(name)
        elif (claims / name).is_dir():
            running.append(name)
    conds = [c for c in H3 if any(u[2] == c for u in units)]
    task_gpus = {}
    for d, t, c in units:
        f = Path(args.runs) / f"{d}_{t}_{c}.jsonl"
        if f.is_file():
            task_gpus.setdefault((d, t), set()).update(json.loads(x)["uuid"][:8] for x in f.open())
    mixed = [f"{d}_{t} {sorted(g)}" for (d, t), g in task_gpus.items() if len(g) > 1]
    per_gpu = collections.Counter(next(iter(g)) for g in task_gpus.values() if len(g) == 1)
    parts, flags = [], []
    summary = {}
    for c in conds:
        mine = {k: v for k, v in rows.items() if k[2] == c}
        n = len(mine)
        rew = {dom: [v["reward"] for k, v in mine.items() if k[0] == dom] for dom in ("airline", "retail")}
        cap = sum(bool(v["cap_turns"]) for v in mine.values())
        rep = sum(bool(v["repeat_turns"]) for v in mine.values())
        emp = sum(bool(v["empty_replies"]) for v in mine.values())
        err = sum(v["tool_errors"] for v in mine.values())
        calls = sum(v["tool_calls"] for v in mine.values())
        stt = sum(bool(v["steered_turns"]) for v in mine.values())
        summary[c] = {"n": n, "cap": cap, "repeat": rep, "empty": emp, "errors": err, "calls": calls, "steered_eps": stt,
                      "reward": {dom: f"{sum(x):.0f}/{len(x)}" for dom, x in rew.items()}}
        parts.append(f"{c[3:]} {n} (a {summary[c]['reward']['airline']} r {summary[c]['reward']['retail']}, cap {cap}, "
                     f"rep {rep}, empty {emp}, err {err}/{calls}" + (f", steered eps {stt}" if c != "h3_detect" else "") + ")")
        if n >= 10 and cap / n >= 0.2:
            flags.append(f"CAP {c} {cap}/{n}")
        if c != "h3_detect":
            both = [k for k in mine if (k[0], k[1], "h3_detect") in rows]
            de = sum(rows[(k[0], k[1], "h3_detect")]["tool_errors"] for k in both)
            ce = sum(mine[k]["tool_errors"] for k in both)
            if ce >= 2 * de and ce - de >= 5:
                flags.append(f"TOOLERR {c} {ce} vs h3_detect {de} on {len(both)} tasks")
            for key, label in (("empty_replies", "EMPTY"), ("repeat_turns", "REPEAT")):
                dn = sum(bool(rows[(k[0], k[1], "h3_detect")][key]) for k in both)
                cn = sum(bool(mine[k][key]) for k in both)
                if cn > dn + 3:
                    flags.append(f"{label} {c} {cn} vs h3_detect {dn} episodes on {len(both)} tasks")
    (R / f"probe/{args.out}.json").write_text(json.dumps(
        {"summary": summary, "flags": flags, "running": running, "failed": failed,
         "rows": [{"domain": k[0], "task": k[1], "cond": k[2], **v} for k, v in rows.items()]}, indent=1))
    if mixed:
        flags.append(f"GPUMIX {mixed}")
    minutes = {}
    if Path(args.runs).exists():
        for f in Path(args.runs).glob("*.jsonl"):
            done = [e for e in (json.loads(x) for x in f.open()) if e.get("event") == "done"]
            if done and "_h3_" in f.stem:
                minutes.setdefault("h3_" + f.stem.split("_h3_")[1], []).append(float(done[-1]["minutes"]))
    steered = [statistics.mean(minutes[c]) for c in ("h3_jlens", "h3_caa", "h3_iti", "h3_austeer") if minutes.get(c)]
    fallback = statistics.mean(steered) if steered else 5.0
    mean_c = {c: statistics.mean(minutes[c]) if minutes.get(c) else fallback for c in H3}
    pend = {c: sum(1 for u in units if u[2] == c and u not in rows and f"{u[0]}_{u[1]}_{u[2]}" not in failed) for c in H3}
    if "h3_sadi" not in conds:
        pend["h3_sadi"] = 100
    work = sum(pend[c] * mean_c[c] for c in H3)
    sadi_lane = pend["h3_sadi"] * mean_c["h3_sadi"] * args.gpu5_share
    eta = max(work / args.workers, sadi_lane)
    finish = time.time() + eta * 60
    times = " ".join(f"{c[3:]} {statistics.mean(v):.1f}/{max(v):.1f}" for c in H3 for v in [minutes.get(c)] if v)
    eta_txt = (f"unit min mean/max {times or '-'} | ETA {time.strftime('%m-%d %H:%M', time.localtime(finish))} "
               f"({work / 60:.1f} worker-h left incl. {pend['h3_sadi']} SADI at {mean_c['h3_sadi']:.1f} min"
               f"{'' if minutes.get('h3_sadi') else ' (steered mean, no SADI data yet)'} / {args.workers} workers; "
               f"GPU 5 SADI lane {sadi_lane / 60:.1f} h)" + (" ETA_PAST_0900" if finish > args.deadline else ""))
    print(f"h3 done {len(rows)}/{len(units)}, running {len(running)}, failed {len(failed)}, tasks per GPU {dict(per_gpu)} | "
          + " | ".join(parts) + " | " + eta_txt
          + (f" | FLAGS {flags}" if flags else " | flags none") + (f" | FAILED {failed}" if failed else ""))


if __name__ == "__main__":
    main()

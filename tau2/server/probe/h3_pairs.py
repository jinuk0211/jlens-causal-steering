"""H3-C pairing invariant (read-only, CPU).  For every finished (task, steered condition) pair h3_detect (A) vs
h3_<m> (B), m in jlens/caa/sadi/iti/austeer: let k = B's first agent turn with the intervention active.
Before k every agent turn must have the same input_ids_sha256 (whole rendered conversation incl. user and tool turns),
the same trigger decision and the same generated_ids_sha256; at k the input must match, A must also have triggered,
and B's hooks must have touched >= 1 position.  Without an active turn the two episodes must be identical (turns,
messages, reward).  Labels: PASS; NONDET (valid, noise) = a turn before k with the same input whose generations differ
and both end with EOS; FAIL = anything else (no max_time in H3, so a cut generation is a FAIL).  PASS1_NONDET (two-pass
methods) cannot occur in H3.  Writes probe/<out>.json, prints one summary line, exit 1 on any FAIL.
Run from tau2-bench/.  --prefix pilot_smoke_h3 --tasks airline:9 for the smoke."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
STEERED = ("h3_jlens", "h3_caa", "h3_sadi", "h3_iti", "h3_austeer")
EOS_TEXT = ("<|im_end|>", "<|endoftext|>")


def episode(prefix, domain, cond, task):
    res = Path("data/simulations") / prefix / domain / cond / f"task_{task}" / "results.json"
    if not res.is_file():
        return None
    try:
        sims = json.loads(res.read_text()).get("simulations") or []
    except json.JSONDecodeError:
        return None
    if len(sims) != 1 or (sims[0].get("reward_info") or {}).get("reward") is None:
        return None
    sim = sims[0]
    tel = Path("data/jlens-telemetry") / prefix / domain / cond / f"{task}-{sim['id']}.jsonl"
    if not tel.is_file():
        if sum(m.get("role") == "assistant" for m in sim["messages"]) > 1:
            return None
        return {"sim": sim, "recs": [], "reward": sim["reward_info"]["reward"]}
    recs = sorted((json.loads(line) for line in tel.open()), key=lambda r: r["turn_index"])
    return {"sim": sim, "recs": recs, "reward": sim["reward_info"]["reward"]}


def iv(rec):
    return rec.get("intervention") or {}


def trig(rec):
    return bool((iv(rec).get("vocab_trigger") or {}).get("triggered"))


def applied(rec):
    i = iv(rec)
    return (int(i.get("applied_decode_positions") or 0) + int(i.get("applied_prefill_positions") or 0)
            + int(i.get("applied_official_edits") or 0))


def eos(text):
    return text.rstrip().endswith(EOS_TEXT)


def first_diff(ga, gb):
    return next((i for i, (x, y) in enumerate(zip(ga, gb)) if x != y), min(len(ga), len(gb)))


def msgs(sim):
    return [(m.get("role"), m.get("content"),
             json.dumps([(t.get("name"), t.get("arguments")) for t in (m.get("tool_calls") or [])], sort_keys=True))
            for m in sim["messages"]]


def check(A, B):
    a, b = A["recs"], B["recs"]
    k = next((r["turn_index"] for r in b if iv(r).get("active")), None)
    info = {"steer_turn": k}
    limit = k if k is not None else max(len(a), len(b))
    for i in range(min(limit, len(a), len(b))):
        if a[i]["input_ids_sha256"] != b[i]["input_ids_sha256"]:
            return "FAIL", f"turn {i}: input differs before the first steered turn", info
        if trig(a[i]) != trig(b[i]):
            return "FAIL", f"turn {i}: trigger {trig(a[i])} vs {trig(b[i])} on the same input", info
        if a[i]["generated_ids_sha256"] != b[i]["generated_ids_sha256"]:
            ga, gb = a[i]["generated_ids"], b[i]["generated_ids"]
            if eos(a[i]["generated_text"]) and eos(b[i]["generated_text"]):
                return "NONDET", (f"turn {i} (unsteered): same input, both end with EOS, generations differ from token "
                                  f"{first_diff(ga, gb)} ({len(ga)} vs {len(gb)} tokens)"), info
            return "FAIL", f"turn {i} (unsteered): generation differs ({len(ga)} vs {len(gb)} tokens, not both EOS)", info
    if k is None:
        if len(a) != len(b):
            return "FAIL", f"never steered but {len(a)} vs {len(b)} agent turns", info
        if A["reward"] != B["reward"]:
            return "FAIL", f"never steered but reward {A['reward']} vs {B['reward']}", info
        if msgs(A["sim"]) != msgs(B["sim"]):
            return "FAIL", "never steered but the conversation differs", info
        return "PASS", "identical episode (never steered)", info
    if k >= len(a):
        return "FAIL", f"steered at turn {k} but h3_detect has only {len(a)} agent turns", info
    if a[k]["input_ids_sha256"] != b[k]["input_ids_sha256"]:
        return "FAIL", f"turn {k}: input of the first steered turn differs", info
    if not (trig(a[k]) and trig(b[k])):
        return "FAIL", f"turn {k}: active without both triggers ({trig(a[k])}/{trig(b[k])})", info
    n = applied(b[k])
    if n == 0:
        return "FAIL", f"turn {k}: intervention active but 0 positions touched", info
    changed = a[k]["generated_ids_sha256"] != b[k]["generated_ids_sha256"]
    info.update(positions=n, changed=changed,
                diverge_token=first_diff(a[k]["generated_ids"], b[k]["generated_ids"]) if changed else None,
                steered_turns=sum(bool(iv(r).get("active")) for r in b))
    return "PASS", (f"identical up to steered turn {k}; {n} positions steered; first steered output "
                    f"{'changed from token ' + str(info['diverge_token']) if changed else 'unchanged'}"), info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="pilot")
    ap.add_argument("--queue", default=str(R / "pilot/queue.txt"))
    ap.add_argument("--tasks", default="", help="domain:task,... (default: every h3 task in the queue)")
    ap.add_argument("--out", default="h3_pairs")
    ap.add_argument("--runs", default=str(R / "pilot/h3_runs"), help="per-unit run metadata (GPU UUID)")
    args = ap.parse_args()
    queued = {}
    for line in Path(args.queue).read_text().splitlines():
        line = line.split("#")[0].strip()
        if line and line.split()[2].startswith("h3_"):
            d, t, c = line.split()
            queued.setdefault((d, t), set()).add(c)
    tasks = [tuple(x.split(":")) for x in args.tasks.split(",")] if args.tasks else list(queued)
    runs = Path(args.runs)

    def uuids(d, t, c):
        f = runs / f"{d}_{t}_{c}.jsonl"
        return {json.loads(x)["uuid"] for x in f.open()} if f.is_file() else set()

    rows = []
    for d, t in tasks:
        A = episode(args.prefix, d, "h3_detect", t)
        for c in STEERED:
            if args.tasks == "" and c not in queued.get((d, t), ()):
                continue
            B = episode(args.prefix, d, c, t)
            if A is None or B is None:
                rows.append({"domain": d, "task": t, "cond": c, "status": "INCOMPLETE"})
                continue
            ua, ub = uuids(d, t, "h3_detect"), uuids(d, t, c)
            if ua and ub and (len(ua | ub) != 1):
                rows.append({"domain": d, "task": t, "cond": c, "status": "FAIL", "why": f"GPU mismatch {sorted(ua)} vs {sorted(ub)}"})
                continue
            status, why, info = check(A, B)
            rows.append({"domain": d, "task": t, "cond": c, "status": status, "why": why, **info,
                         "gpu_uuid": next(iter(ua | ub), None),
                         "reward_detect": A["reward"], "reward_cond": B["reward"],
                         "turns_detect": len(A["recs"]), "turns_cond": len(B["recs"])})
    done = [r for r in rows if r["status"] != "INCOMPLETE"]
    cnt = Counter(r["status"] for r in done)
    steered = [r for r in done if r.get("steer_turn") is not None and r["status"] != "FAIL"]
    (R / f"probe/{args.out}.json").write_text(json.dumps(rows, indent=1))
    bad = [r for r in done if r["status"] in ("FAIL", "NONDET")]
    per = {c[3:]: f"{sum(r.get('steer_turn') is not None for r in done if r['cond'] == c)}/"
                  f"{sum(r['cond'] == c for r in done)}" for c in STEERED}
    print(f"h3 pairs checked {len(done)}/{len(rows)}: PASS {cnt['PASS']}, NONDET(valid, noise) {cnt['NONDET']}, "
          f"FAIL {cnt['FAIL']}; steered pairs {len(steered)} (per condition steered/checked {per}), first steered output "
          f"changed {sum(bool(r.get('changed')) for r in steered)}/{len(steered)}"
          + "".join(f" | {r['status']} {r['domain'][0]}{r['task']} {r['cond']}: {r['why']}" for r in bad))
    return 1 if cnt["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())

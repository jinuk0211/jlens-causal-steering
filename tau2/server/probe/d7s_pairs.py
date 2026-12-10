"""D7s pairing invariant (read-only, CPU).  For every finished (task, seed) pair of d7obs_s<k> / <B>_s<k> (B = d7c10 by
default; --b errguard --tasks 10,15,17,21 --out eg_pairs for the errguard set; --b-prefix pilot_smoke for a smoke):
the agent turns before d7c10's first regenerated turn must have identical input_ids_sha256 (the whole
rendered conversation incl. user turns) and generated_ids_sha256; at the regenerated turn the input sha
must match and d7c10's first (unsteered) pass must equal d7obs's generation token for token; without a
regeneration every turn, the turn count and the reward must match.  Writes probe/d7s_pairs.json and
prints one summary line; exit code 1 if any pair FAILs.  Run from tau2-bench/.
Labels for a same-input turn whose generations differ (h-04, 11-17): TIME_CUTOFF (censored) = the shorter one has
no EOS and is a strict prefix of the longer one (max_time); NONDET (valid, noise) = not regenerated, both end with
EOS; PASS1_NONDET (valid) = the regenerated turn, both end with EOS and the parsed tool calls match (pass 1 is
discarded either way); anything else = FAIL."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
TASKS = "10,15,17,21,38,39,41"


def episode(cond, task, prefix="pilot"):
    sim_root = Path("data/simulations") / prefix / "airline"
    tel_root = Path("data/jlens-telemetry") / prefix / "airline"
    res = sim_root / cond / f"task_{task}" / "results.json"
    if not res.is_file():
        return None
    try:
        sims = json.loads(res.read_text()).get("simulations") or []
    except json.JSONDecodeError:
        return None
    if len(sims) != 1 or (sims[0].get("reward_info") or {}).get("reward") is None:
        return None
    sim = sims[0]
    tel = tel_root / cond / f"{task}-{sim['id']}.jsonl"
    if not tel.is_file():
        # no generated agent turn (user stopped right after the fixed greeting): nothing to log
        if sum(m.get("role") == "assistant" for m in sim["messages"]) > 1:
            return None
        return {"sim": sim, "recs": [], "reward": sim["reward_info"]["reward"]}
    recs = sorted((json.loads(line) for line in tel.open()), key=lambda r: r["turn_index"])
    return {"sim": sim, "recs": recs, "reward": sim["reward_info"]["reward"]}


def msgs(sim):
    return [(m.get("role"), m.get("content"),
             json.dumps([(t.get("name"), t.get("arguments")) for t in (m.get("tool_calls") or [])], sort_keys=True))
            for m in sim["messages"]]


def sha(ids):
    return hashlib.sha256(json.dumps(list(ids)).encode()).hexdigest()


def check(obs, c10):
    a, b = obs["recs"], c10["recs"]
    regen = next((r["turn_index"] for r in b if ((r["intervention"] or {}).get("rewrite") or {}).get("regenerated")), None)
    limit = regen if regen is not None else max(len(a), len(b))
    for i in range(min(limit, len(a), len(b))):
        if a[i]["input_ids_sha256"] != b[i]["input_ids_sha256"]:
            return "FAIL", f"turn {i}: input differs (user/tool side)", regen, i
        if a[i]["generated_ids_sha256"] != b[i]["generated_ids_sha256"]:
            ga, gb = a[i]["generated_ids"], b[i]["generated_ids"]
            if time_cutoff(ga, gb, a[i]["generated_text"], b[i]["generated_text"]):
                return "TIME_CUTOFF", (f"turn {i}: generation cut without EOS ({len(ga)} vs {len(gb)} tokens, "
                                       f"EOS {eos(a[i]['generated_text'])}/{eos(b[i]['generated_text'])}), "
                                       f"the shorter is a strict prefix"), regen, i
            if eos(a[i]["generated_text"]) and eos(b[i]["generated_text"]):
                return "NONDET", (f"turn {i} (not regenerated): same input, both end with EOS, generations differ from "
                                  f"token {first_diff(ga, gb)} ({len(ga)} vs {len(gb)} tokens; tool calls "
                                  f"{'same' if calls(a[i]['tool_calls']) == calls(b[i]['tool_calls']) else 'differ'})"), regen, i
            return "FAIL", f"turn {i}: agent generation differs", regen, i
    if regen is None:
        if len(a) != len(b):
            return "FAIL", f"no regeneration but {len(a)} vs {len(b)} agent turns", regen, min(len(a), len(b))
        if obs["reward"] != c10["reward"]:
            return "FAIL", f"no regeneration but reward {obs['reward']} vs {c10['reward']}", regen, None
        ma, mb = msgs(obs["sim"]), msgs(c10["sim"])
        if ma != mb:
            k = next((i for i, (x, y) in enumerate(zip(ma, mb)) if x != y), min(len(ma), len(mb)))
            return "FAIL", f"no regeneration but conversation differs at message {k} ({ma[k][0] if k < len(ma) else '-'})", regen, None
        return "PASS", "identical episode (no regeneration)", regen, None
    if regen >= len(a):
        return "FAIL", f"B regenerated at turn {regen} but A has only {len(a)} turns", regen, regen
    first = b[regen]["intervention"]["rewrite"]["first"]
    if first["input_ids_sha256"] != a[regen]["input_ids_sha256"]:
        return "FAIL", f"turn {regen}: input before regeneration differs", regen, regen
    if sha(first["generated_ids"]) != sha(a[regen]["generated_ids"]):
        ga, gb = first["generated_ids"], a[regen]["generated_ids"]
        if time_cutoff(ga, gb, first["generated_text"], a[regen]["generated_text"]):
            return "TIME_CUTOFF", f"turn {regen}: B pass 1 / A cut without EOS, the shorter is a strict prefix", regen, regen
        if eos(first["generated_text"]) and eos(a[regen]["generated_text"]) and calls(first["tool_calls"]) == calls(a[regen]["tool_calls"]):
            return "PASS1_NONDET", (f"turn {regen} (regenerated, pass 1 discarded): same input, both end with EOS, same "
                                    f"tool calls, pass 1 differs from A from token {first_diff(ga, gb)} "
                                    f"({len(ga)} vs {len(gb)} tokens)"), regen, regen
        return "FAIL", f"turn {regen}: B pass 1 differs from A", regen, regen
    return "PASS", f"identical up to and incl. pass 1 of regenerated turn {regen}", regen, None


EOS_TEXT = ("<|im_end|>", "<|endoftext|>")


def eos(text):
    return text.rstrip().endswith(EOS_TEXT)


def calls(tool_calls):
    return [(c.get("name"), json.dumps(c.get("arguments"), sort_keys=True)) for c in tool_calls or []]


def first_diff(ga, gb):
    return next((i for i, (x, y) in enumerate(zip(ga, gb)) if x != y), min(len(ga), len(gb)))


def time_cutoff(ga, gb, ta, tb):
    """The shorter generation stopped without EOS (wall-clock max_time) and is a strict prefix of the longer one."""
    (short, ts), (long_, _) = sorted(((list(ga), ta), (list(gb), tb)), key=lambda x: len(x[0]))
    return not eos(ts) and len(short) < len(long_) and long_[: len(short)] == short


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--b", default="d7c10")
    ap.add_argument("--tasks", default=TASKS)
    ap.add_argument("--seeds", default="1,2,3,4,5,6")
    ap.add_argument("--out", default="d7s_pairs")
    ap.add_argument("--b-prefix", default="pilot")
    ap.add_argument("--a", default="d7obs")
    ap.add_argument("--a-prefix", default="pilot")
    ap.add_argument("--no-cutoff", action="store_true", help="no max_time in these runs: TIME_CUTOFF counts as FAIL")
    args = ap.parse_args()
    tasks = args.tasks.split(",")
    seeds = [int(x) for x in args.seeds.split(",")]
    total = len(tasks) * len(seeds)
    rows = []
    for seed in seeds:
        for task in tasks:
            obs, c10 = episode(f"{args.a}_s{seed}", task, args.a_prefix), episode(f"{args.b}_s{seed}", task, args.b_prefix)
            if obs is None or c10 is None:
                rows.append({"task": task, "seed": seed, "status": "INCOMPLETE"})
                continue
            status, why, regen, first_diff = check(obs, c10)
            if status == "TIME_CUTOFF" and args.no_cutoff:
                status, why = "FAIL", f"TIME_CUTOFF pattern without max_time: {why}"
            rows.append({"task": task, "seed": seed, "status": status, "first_diff_turn": first_diff, "why": why,
                         "regen_turn": regen, "reward_obs": obs["reward"], "reward_c10": c10["reward"],
                         "turns_obs": len(obs["recs"]), "turns_c10": len(c10["recs"])})
    done = [r for r in rows if r["status"] != "INCOMPLETE"]
    by = {s: [r for r in done if r["status"] == s] for s in ("PASS", "PASS1_NONDET", "NONDET", "TIME_CUTOFF", "FAIL")}
    fails = by["FAIL"]
    regens = [r for r in done if r.get("regen_turn") is not None]
    text = json.dumps(rows, indent=1)
    (R / f"probe/{args.out}.json").write_text(text)
    (R / f"probe/{args.out}_status.json").write_text(text)
    print(f"pairs checked {len(done)}/{total}: PASS {len(by['PASS'])}, PASS1_NONDET(valid) {len(by['PASS1_NONDET'])}, "
          f"NONDET(valid, noise) {len(by['NONDET'])}, TIME_CUTOFF(censored) {len(by['TIME_CUTOFF'])}, "
          f"FAIL {len(fails)}; pairs with a {args.b} regeneration {len(regens)}"
          + "".join(f" | {r['status']} t{r['task']} s{r['seed']}: {r['why']}"
                    for r in fails + by["PASS1_NONDET"] + by["NONDET"] + by["TIME_CUTOFF"]))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

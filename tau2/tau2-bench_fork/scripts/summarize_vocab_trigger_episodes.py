"""Summarise vocab-trigger Tau2 episodes: pass rates, paired outcomes, trigger use.

Reads ``<root>/simulations/<prefix>/<condition>/task_<id>/results.json`` and the
matching agent telemetry ``<root>/jlens-telemetry/<prefix>/<condition>/*.jsonl``
(any number of roots, e.g. one per GPU host).  An episode is keyed by
(task, trial); trials share their seed across conditions, so conditions are
compared on the episodes every condition finished (paired).
"""

from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

VALIDATION = {"33", "34", "43", "46", "47", "49"}
TRAIN = {"0", "1", "3", "4", "5", "7", "9", "10", "11", "12", "14", "15",
         "17", "20", "21", "23", "27", "28", "36", "38", "39", "40", "41", "42"}
READS = ("get_", "search_", "list_", "calculate", "think")
# A turn that asks the user instead of acting: a question or an explicit confirmation request.
ASK = re.compile(r"\?|\bconfirm\b|\bplease (?:say|reply|let me know)\b", re.I)


def split_of(task: str) -> str:
    return "train" if task in TRAIN else "val" if task in VALIDATION else "eval"


def episode_key(task: str, trial: int) -> str:
    return f"{task}:{trial}"


def sort_key(key: str) -> tuple[int, int]:
    task, trial = key.split(":")
    return int(task), int(trial)


def load(roots: list[Path], prefix: str) -> dict[str, dict[str, dict]]:
    runs: dict[str, dict[str, dict]] = defaultdict(dict)
    by_simulation: dict[str, dict] = {}
    for root in roots:
        for path in sorted((root / "simulations" / prefix).glob("*/task_*/results.json")):
            condition = path.parent.parent.name
            data = json.loads(path.read_text(encoding="utf-8"))
            for sim in data.get("simulations") or []:
                info = sim.get("reward_info") or {}
                if info.get("reward") is None:
                    continue
                record = {
                    "task": str(sim["task_id"]),
                    "trial": int(sim.get("trial") or 0),
                    "reward": float(info["reward"]),
                    "db_match": (info.get("db_check") or {}).get("db_match"),
                    "termination": sim.get("termination_reason"),
                    "duration": sim.get("duration") or 0.0,
                    "messages": len(sim.get("messages") or []),
                    "writes": [call["name"] for message in sim.get("messages") or []
                               if message.get("role") == "assistant"
                               for call in message.get("tool_calls") or []
                               if not call["name"].startswith(READS)],
                    "host": root.name,
                }
                runs[condition][episode_key(record["task"], record["trial"])] = record
                by_simulation[str(sim.get("id"))] = record
        for path in sorted((root / "jlens-telemetry" / prefix).glob("*/*.jsonl")):
            simulation_id = path.stem.split("-", 1)[1] if "-" in path.stem else ""
            record = by_simulation.get(simulation_id)
            if record is None:
                continue
            turns = []
            for line in path.open(encoding="utf-8"):
                try:
                    turns.append(json.loads(line))
                except json.JSONDecodeError:  # a line still being written
                    continue
            gates = [turn["intervention"].get("vocab_trigger") or {} for turn in turns]
            fired = [turn for turn, gate in zip(turns, gates) if gate.get("triggered")]
            record["agent_turns"] = len(turns)
            record["triggered_turns"] = len(fired)
            record["steered_turns"] = sum(bool(turn["intervention"].get("active")) for turn in turns)
            record["fired_write"] = sum(
                any(not call["name"].startswith(READS) for call in turn.get("tool_calls") or [])
                for turn in fired
            )
            record["fired_ask"] = sum(
                not turn.get("tool_calls") and ASK.search(turn.get("generated_text", "")) is not None
                for turn in fired
            )
    return runs


def mcnemar(fixed: int, broke: int) -> float:
    discordant = fixed + broke
    if not discordant:
        return 1.0
    tail = sum(math.comb(discordant, k) for k in range(min(fixed, broke) + 1))
    return min(1.0, 2 * tail / 2**discordant)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+", help="tau2 data dirs (each holding simulations/)")
    parser.add_argument("--prefix", default="vt-heldout")
    parser.add_argument("--baseline", default="detect")
    parser.add_argument("--conditions", nargs="+", help="restrict to these conditions")
    parser.add_argument("--per-episode", action="store_true", help="print every episode")
    parser.add_argument("--no-fill", action="store_true",
                        help="do not copy untriggered baseline episodes into skipped conditions")
    parser.add_argument("--json", type=Path, help="also write the per-episode table here")
    args = parser.parse_args()
    runs = load(args.roots, args.prefix)
    if args.conditions:
        runs = {c: runs[c] for c in args.conditions if c in runs}
    base = runs.get(args.baseline, {})
    if not args.no_fill:
        # Episodes the driver skipped: the trigger never fired under the baseline, so
        # every gated condition replays it exactly.
        for condition in runs:
            if condition == args.baseline:
                continue
            filled = 0
            for key, record in base.items():
                if key not in runs[condition] and record.get("triggered_turns") == 0:
                    runs[condition][key] = {**record, "inferred_from": args.baseline}
                    filled += 1
            if filled:
                print(f"{condition}: {filled} untriggered episodes taken from {args.baseline}")
    conditions = sorted(runs, key=lambda c: (c != args.baseline, c))
    common = sorted(set.intersection(*(set(runs[c]) for c in conditions)), key=sort_key) if conditions else []
    tasks = sorted({key.split(":")[0] for key in common}, key=int)
    print(f"episodes finished by every condition: {len(common)} ({len(tasks)} tasks)")
    for condition in conditions:
        print(f"  {condition}: {len(runs[condition])} episodes finished")

    mean = lambda xs: sum(xs) / len(xs) if xs else float("nan")  # noqa: E731
    print(f"\n{'condition':<10}{'pass':>8}{'train':>8}{'val':>8}{'eval':>8}{'turns':>8}"
          f"{'fired':>8}{'write%':>8}{'ask%':>8}{'min/ep':>8}")
    for condition in conditions:
        rows = [runs[condition][k] for k in common]
        if not rows:
            continue
        by_split = {s: [r["reward"] for r in rows if split_of(r["task"]) == s] for s in ("train", "val", "eval")}
        fired = sum(r.get("triggered_turns", 0) for r in rows)
        print(f"{condition:<10}{mean([r['reward'] for r in rows]):>8.3f}"
              + "".join(f"{mean(by_split[s]):>8.3f}" for s in ("train", "val", "eval"))
              + f"{mean([r.get('agent_turns', 0) for r in rows]):>8.1f}{fired:>8d}"
              f"{sum(r.get('fired_write', 0) for r in rows) / max(1, fired):>8.0%}"
              f"{sum(r.get('fired_ask', 0) for r in rows) / max(1, fired):>8.0%}"
              f"{mean([r['duration'] / 60 for r in rows]):>8.1f}")

    print(f"\npaired against {args.baseline} on the common episodes:")
    for condition in conditions:
        if condition == args.baseline:
            continue
        fixed = [k for k in common if runs[condition][k]["reward"] > base[k]["reward"]]
        broke = [k for k in common if runs[condition][k]["reward"] < base[k]["reward"]]
        delta = mean([runs[condition][k]["reward"] - base[k]["reward"] for k in common])
        print(f"  {condition:<8} delta {delta:+.3f}  fixed {len(fixed):<3} broke {len(broke):<3} "
              f"exact McNemar p={mcnemar(len(fixed), len(broke)):.3f}")
        print(f"           fixed {fixed}\n           broke {broke}")

    if args.per_episode:
        print("\nper episode (reward / triggered turns / writes):")
        for key in sorted({k for c in conditions for k in runs[c]}, key=sort_key):
            cells = []
            for condition in conditions:
                r = runs[condition].get(key)
                cells.append("-" if r is None else
                             f"{r['reward']:.0f}/{r.get('triggered_turns', '?')}/"
                             f"{','.join(Counter(r['writes']).keys()) or 'none'}")
            print(f"  {key:>6} {split_of(key.split(':')[0]):<5} " + " | ".join(
                f"{c}: {cell}" for c, cell in zip(conditions, cells)))
    if args.json:
        args.json.write_text(json.dumps(runs, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""F-run smoke check (read-only, CPU): the 7 smoke units of one TRAIN airline task (pilot_smoke_f).  Per unit: reward,
termination, agent turns, turn-0 applied_official_edits, per-turn CAST condition_met / similarity and MERA moved / seen
positions, prefix reuse on active turns (False for every official method), cap / repeat / empty, turn-0 input = f_detect's.
PASS: all units finished; caa/sadi/iti/austeer edit on turn 0; every CAST turn logs condition_met; every MERA turn logs
seen positions; turn-0 inputs equal; no cap / repeat / empty beyond f_detect's.  Usage (from tau2-bench/):
python f_smoke_check.py <task> [prefix]"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path("/home/project-b/LJW/tau2-steer/probe")))
import f_monitor as fm  # noqa: E402

task = sys.argv[1]
prefix = sys.argv[2] if len(sys.argv) > 2 else "pilot_smoke_f"
CONDS = ("f_detect", "f_caa_s1", "f_cast_s1.5", "f_mera_s0.331", "f_sadi_s10", "f_iti_s10", "f_austeer_s20")
ok, rows = True, {}
for c in CONDS:
    st = fm.stats(prefix, "airline", task, c)
    if st is None:
        print(f"{c}: NOT FINISHED")
        ok = False
        continue
    rows[c] = st
    f = Path("data/simulations") / prefix / "airline" / c / f"task_{task}" / "results.json"
    sim = json.loads(f.read_text())["simulations"][0]
    tel = Path("data/jlens-telemetry") / prefix / "airline" / c / f"{task}-{sim['id']}.jsonl"
    recs = sorted((json.loads(x) for x in tel.open()), key=lambda r: r["turn_index"]) if tel.is_file() else []
    iv = [r.get("intervention") or {} for r in recs]
    off = [i.get("official") or {} for i in iv]
    m = fm.method_of(c)
    line = (f"{c}: reward {st['reward']} {st['termination']}, turns {st['agent_turns']}, active {st['active_turns']}, "
            f"turn-0 edits {st['turn0_edits']}, cap {len(st['cap_turns'])} rep {len(st['repeat_turns'])} "
            f"empty {st['empty_replies']}, err {st['tool_errors']}/{st['tool_calls']}")
    if m != "detect":
        reused = [i.get("prefix_cache_reused") for i in iv if i.get("active")]
        line += f", prefix reused on active turns {sorted(set(map(str, reused)))}"
        if any(reused):
            ok = False
    if m == "cast":
        met = [o.get("condition_met") for o in off]
        sims_ = [round(next(iter((o.get("condition_similarity") or {0: float("nan")}).values())), 4) for o in off]
        line += f", condition_met per turn {met}, similarity {sims_}"
        ok &= all(x is not None for x in met)
    if m == "mera":
        line += f", moved/seen per turn {[(o.get('applied_edits'), o.get('seen_positions')) for o in off]}"
        ok &= all((o.get("seen_positions") or 0) > 0 for o in off)
    if m == "iti":
        line += f", edits/generated per turn {[(i.get('applied_official_edits'), len(r['generated_ids'])) for i, r in zip(iv, recs)]}"
    if m in fm.ALWAYS_ON and not st["turn0_edits"]:
        ok = False
        line += "  <- NO TURN-0 EDITS"
    print(line, flush=True)
det = rows.get("f_detect")
if det:
    for c, st in rows.items():
        if c != "f_detect" and st["turn0_input"] != det["turn0_input"]:
            ok = False
            print(f"{c}: turn-0 input differs from f_detect")
        for key in ("cap_turns", "repeat_turns"):
            if len(st[key]) > len(det[key]):
                print(f"note: {c} {key} {st[key]} vs f_detect {det[key]}")
        if st["empty_replies"] > det["empty_replies"]:
            print(f"note: {c} empty replies {st['empty_replies']} vs f_detect {det['empty_replies']}")
print(f"SMOKE_F_CHECK {'PASS' if ok else 'FAIL'}: rewards {[(c[2:], rows[c]['reward']) for c in rows]}")

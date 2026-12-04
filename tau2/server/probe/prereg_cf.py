"""Write artifacts/cf_errguard_prereg.json before any cf_* episode runs (CONFIRMATORY, held-out, h-04 loop 11-17)."""

import datetime
import json
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
OUT = R / "artifacts/cf_errguard_prereg.json"
TASKS = ["8", "16", "32"]
SEEDS = list(range(1, 9))
if OUT.exists():
    raise SystemExit(f"{OUT} exists")
for pre in ("pilot", "pilot_smoke"):
    assert not list((R / "tau2-bench/data/simulations" / pre / "airline").glob("cf_*")), f"cf outputs already exist in {pre}"
note_text = json.loads((R / "artifacts/d7c_prereg.json").read_text())["note_text"]
eg = json.loads((R / "artifacts/errguard_prereg.json").read_text())
prereg = {
    "name": "cf_errguard",
    "status": "CONFIRMATORY (held-out tasks; method fixed by the exploratory errguard run, artifacts/errguard_prereg.json)",
    "recorded_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    "recorded_before_any_cf_episode": True,
    "requested_by": "h-04 research loop (message 11-17 ~10:40, after errguard exploratory PASS)",
    "tasks": TASKS,
    "task_selection": ("all airline held-out (tau2 test split) tasks with at least one write turn directly after a tool "
                       "'Error' in any earlier run: t8 (pilot_user4b/detect), t16 (pilot/detect), t32 (pilot/detect); one "
                       "such write per task, each in a single greedy episode. Selected on the gate's applicability, not on "
                       "any errguard outcome; no held-out task has been run with errguard."),
    "seeds": SEEDS,
    "conditions": {
        "cf_obs_s<k>": ("jlens_rewrite, rewrite_mode observe, rewrite_gate after_error: the gate (after_error) and the "
                        "refusal ranks are recorded on every turn, nothing is regenerated"),
        "cf_eg_s<k>": ("identical to errguard: rewrite_mode gate, rewrite_gate after_error, rewrite_style note, strength 0, "
                       "note = '[system note] ' + D7c note_text"),
        "note": "[system note] " + note_text,
        "spec": "artifacts/d7_rewrite_r10_exploratory.json (write prefixes; ranks logged only)",
    },
    "episodes": len(TASKS) * len(SEEDS) * 2,
    "protocol": {
        "agent": "Qwen3.5-4B, greedy, max_new_tokens 4096, NO max_time (removed for cf_* only; existing pilot conditions unchanged)",
        "user": "Qwen3.5-9B user server (GPU 2, seeding fix of 11-17 04:28), temperature 0.7, tau2 --seed k",
        "pairing": ("cf_obs_s<k> and cf_eg_s<k> of the same task are adjacent in the queue and start together: a worker that "
                    "claims one of them waits until the partner is claimed (or finished) by another worker, so each pair "
                    "runs concurrently on GPU 5"),
        "gpu": "project-b GPU 5, 4 workers (2 pairs at a time)",
        "outputs": "new condition names only (data/simulations/pilot/airline/cf_*); nothing overwritten",
    },
    "primary_endpoint": "total oracle violations (reserve/qual/oracle.py label_episode, all types incl. retry_switch), cf_eg vs cf_obs over the paired episodes",
    "secondary": ["reward", "write turns directly after a tool Error (count)", "regenerations in cf_eg",
                  "pairing invariant statuses"],
    "confirmation_criteria": {
        "violations": "cf_eg total oracle violations <= 50% of cf_obs",
        "reward": "cf_eg rewarded episodes >= cf_obs rewarded episodes - 1",
        "power_rule": "if cf_obs has fewer than 2 oracle violations: verdict withheld as UNDERPOWERED (neither pass nor fail)",
        "rule": "CONFIRMED iff both hold (and not underpowered); primary analysis over all paired episodes",
    },
    "pairing_invariant": ("probe/d7s_pairs.py --a cf_obs --b cf_eg --tasks 8,16,32 --seeds 1-8 --no-cutoff --out cf_pairs: "
                          "same labels as errguard (PASS, PASS1_NONDET valid, NONDET valid/noise) except that TIME_CUTOFF "
                          "counts as FAIL (no max_time); any FAIL stops the loop and is diagnosed before scoring"),
    "scoring": "h-04 (eg_eval style)",
    "exploratory_reference": {"errguard_prereg": "artifacts/errguard_prereg.json",
                              "errguard_result": "PASS (exploratory): violations 4 -> 1, reward 13 -> 15/24; clean pairs 4 -> 0 (all in t21)"},
}
OUT.write_text(json.dumps(prereg, indent=1, ensure_ascii=False))
line = (f"- {datetime.datetime.now():%m-%d %H:%M} [tau2-pilot fork] cf_errguard PRE-REGISTRATION (CONFIRMATORY, held-out) "
        f"recorded before any cf episode (artifacts/cf_errguard_prereg.json, h-04 loop): tasks 8,16,32 (all held-out tasks with "
        f"a post-error write in any earlier run) x seeds 1-8 x cf_obs (observe, after_error logged) / cf_eg (= errguard), 48 "
        f"episodes, GPU 5; agent max_time removed for cf_* only; pairs start together (partner barrier); primary = oracle "
        f"violations; CONFIRMED iff cf_eg <= 50% of cf_obs AND reward >= cf_obs - 1; cf_obs < 2 violations -> UNDERPOWERED "
        f"(withheld); pairing as errguard but TIME_CUTOFF = FAIL.")
with open(R / "reserve/changes.md", "a") as f:
    f.write(line + "\n")
print(line)

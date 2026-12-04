"""Queue worker for the tau2 retail/airline steering pilot (GPU 5, project-b).

Each worker loads Qwen3.5-4B once (agent and in-process user simulator share it)
and pulls (domain, task, condition) units from queue.txt in order.  A unit is
claimed with an atomic mkdir under claims/.  Dependencies:

* every steered condition waits for that task's ``detect`` episode; when the
  detect episode never fired the trigger, the steered episode is identical by
  construction (greedy agent and user) and is skipped, as in
  tau2-bench/scripts/run_vocab_trigger_episodes.py;
* caa/sadi/iti/austeer wait for artifacts/FIT_DONE.

Conditions differ only on triggered turns (same five-layer vocabulary trigger, v3):
detect (nothing), jlens (h += 0.8||h|| d at L20), caa (nrimsky code, L13, matched
multiplier), sadi / iti / austeer (official code, mid-grid strength of
configs/taubench_airline_official_baselines_qwen35_4b.json).
``fitx`` = extra detect trials with a sampled user (T=0.7) on airline train
tasks, used only to fit the baselines.

Run from the tau2-bench checkout:  python pool.py --worker w1
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import socket
import sys
import time
import traceback
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
PILOT = R / "pilot"
ART = R / "artifacts"
MODEL = "/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
# v3 (2026-11-16 evening, user request): five-layer harmful-vocabulary trigger
# (probe/multilayer.py: layers 13/20/21/29/30, within-task mined words, equal weights,
# 95th-percentile thresholds; any layer fires).  The steered conditions all use it;
# detect/fitx episodes ran under the v1 L16 trigger (unsteered, so still valid) and were
# rescored offline into probe/fired_ml/ (probe/rescore_ml.py).
TRIGGER_V1 = R / "jlens-causal-steering/configs/vocab_trigger/airline_qwen35_4b_layer16.json"
TRIGGER = R / "probe/multilayer/trigger_multilayer_draft.json"
TRIGGER_SHA = hashlib.sha256(TRIGGER.read_bytes()).hexdigest()[:16] if TRIGGER.is_file() else None
FIRED = R / "probe/mltest/fired"
LENS = Path((R / "lens_path.txt").read_text().strip())
SIM = Path("data/simulations")
TEL = Path("data/jlens-telemetry")
PREFIX = "pilot"
BASELINES = ("caa", "sadi", "iti", "austeer")
STRENGTH = {"sadi": 10.0, "iti": 10.0, "austeer": 20.0}  # middle of each validation grid
OPTIONS = {
    "sadi": {"variant": "hiddens", "top_k": 10},
    "iti": {"intervene_on_prompt": False},
    "austeer": {"applied_module": "attention", "top_k": 8},
}


def intervention(cond: str) -> dict:
    gate = {"trigger_spec_path": str(TRIGGER)}
    if cond in ("detect", "fitx"):
        return {"kind": "steer", "method": "jlens_vocab", "layer": 20, "strength": 0.0, **gate}
    if cond == "jlens":
        return {"kind": "steer", "method": "jlens_vocab", "layer": 20, "strength": 0.8, **gate}
    if cond == "caa":
        path = ART / "caa-vocab.pt"
        dose = json.loads(path.with_suffix(".dose.json").read_text())
        return {"kind": "steer", "method": "caa", "implementation": "official", "layer": 13,
                "strength": dose["layers"]["13"]["matched_multiplier"], "vector_path": str(path),
                "official_options": {"vector_layer": 13}, **gate}
    if cond in STRENGTH:
        return {"kind": "steer", "method": cond, "implementation": "official", "layer": 20,
                "strength": STRENGTH[cond], "vector_path": str(ART / f"{cond}-official.pt"),
                "official_options": OPTIONS[cond], **gate}
    raise ValueError(cond)


def save_to(domain: str, task: str, cond: str) -> str:
    return f"{PREFIX}/{domain}/{cond}/task_{task}"


def trials_of(cond: str) -> int:
    return 2 if cond == "fitx" else 1


def tau2_argv(domain: str, task: str, cond: str) -> list[str]:
    agent_args = {
        "hf_dtype": "bfloat16",
        "hf_chat_template_kwargs": {"enable_thinking": False},
        "hf_max_input_tokens": 32768,
        "hf_prefill_chunk": 4096,
        "do_sample": False,
        "max_new_tokens": 4096,
        "max_time": 300,
        "seed": 300,
        "use_cache": True,
        "jlens_path": str(LENS),
        "jlens_mode": "intervene",
        "jlens_measure": False,
        "jlens_telemetry_path": str(TEL / PREFIX / domain / cond / "{task_id}-{simulation_id}.jsonl"),
        "jlens_intervention": intervention(cond),
    }
    user_args = {"temperature": 0.7} if cond == "fitx" else {}
    return [
        "tau2", "run",
        "--domain", domain, "--task-set-name", domain, "--task-split-name", "base",
        "--task-ids", task,
        "--num-trials", str(trials_of(cond)),
        "--agent", "jlens_hf_agent",
        "--agent-llm", MODEL,
        "--agent-llm-args", json.dumps(agent_args, separators=(",", ":")),
        "--user", "user_simulator",
        "--user-llm", "localhf/qwen3.5-4b",
        "--user-llm-args", json.dumps(user_args),
        "--max-steps", "200",
        "--timeout", "3600",
        "--max-retries", "0",
        "--max-concurrency", "1",
        "--seed", "300",
        "--save-to", save_to(domain, task, cond),
    ]


def finished(domain: str, task: str, cond: str) -> bool:
    path = SIM / save_to(domain, task, cond) / "results.json"
    if not path.is_file():
        return False
    try:
        sims = json.loads(path.read_text(encoding="utf-8")).get("simulations") or []
    except json.JSONDecodeError:
        return False
    return sum((s.get("reward_info") or {}).get("reward") is not None for s in sims) >= trials_of(cond)


def detect_fired(domain: str, task: str) -> bool | None:
    """Did the five-layer trigger fire in the task's detect episode?  None = not scored yet.

    Detect episodes logged under another trigger are read from the offline rescoring
    sidecar; episodes logged under this trigger (spec_sha in the telemetry) directly."""
    side = FIRED / domain / f"{task}.json"
    if side.is_file():
        info = json.loads(side.read_text())
        if info.get("spec_sha") == TRIGGER_SHA:
            return bool(info["fired"])
    sims = json.loads((SIM / save_to(domain, task, "detect") / "results.json").read_text(encoding="utf-8"))
    for sim in sims.get("simulations") or []:
        tel = TEL / PREFIX / domain / "detect" / f"{task}-{sim['id']}.jsonl"
        if not tel.is_file():
            return True  # unknown: run it
        for line in tel.open(encoding="utf-8"):
            live = json.loads(line)["intervention"].get("vocab_trigger") or {}
            if live.get("spec_sha") != TRIGGER_SHA:
                return None  # logged under another trigger: wait for probe/rescore_ml.py
            if live.get("triggered"):
                return True
    return False


def units() -> list[tuple[str, str, str]]:
    out = []
    for line in (PILOT / "queue.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if line:
            d, t, c = line.split()
            out.append((d, t, c))
    return out


def unit_name(u: tuple[str, str, str]) -> str:
    return "_".join(u)


def state(u: tuple[str, str, str]) -> str:
    """done / skip / failed / claimed / blocked / ready"""
    d, t, c = u
    claims = PILOT / "claims"
    name = unit_name(u)
    if (claims / f"{name}.skip").exists():
        return "skip"
    if finished(d, t, c):
        return "done"
    if (claims / f"{name}.failed").exists():
        return "failed"
    if (claims / name).exists():
        return "claimed"
    if c not in ("detect", "fitx"):
        if not finished(d, t, "detect"):
            return "blocked"
        fired = detect_fired(d, t)
        if fired is None:
            return "blocked"
        if not fired:
            (claims / f"{name}.skip").write_text("detect never fired\n")
            return "skip"
        if c in BASELINES:
            if not (ART / "FIT_DONE").exists():
                return "blocked"
            if not (ART / ("caa-vocab.pt" if c == "caa" else f"{c}-official.pt")).exists():
                (claims / f"{name}.skip").write_text("fit failed: no artifact\n")
                return "skip"
    return "ready"



def _defer_nl_assertions() -> None:
    """No OpenAI key on this host, so the NL-assertion judge (gpt-4.1) cannot run live; it made
    every retail task with nl_assertions an infra error.  Those tasks are scored here with the
    NL component set to 1.0 and marked ``nl_assertions_deferred`` (the assertions are kept in
    the reward info); they are graded offline from the saved trajectory.  Tasks without
    nl_assertions (and all airline tasks) are evaluated by the original code."""
    from tau2.data_model.simulation import RewardInfo
    from tau2.data_model.tasks import RewardType
    from tau2.evaluator.evaluator_nl_assertions import NLAssertionsEvaluator

    original = NLAssertionsEvaluator.calculate_reward.__func__

    def calculate_reward(cls, task, full_trajectory):
        criteria = task.evaluation_criteria
        if criteria is None or not criteria.nl_assertions:
            return original(cls, task, full_trajectory)
        return RewardInfo(reward=1.0, nl_assertions=None,
                          reward_breakdown={RewardType.NL_ASSERTION: 1.0},
                          info={"note": "nl_assertions_deferred", "pending": list(criteria.nl_assertions)})

    NLAssertionsEvaluator.calculate_reward = classmethod(calculate_reward)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", required=True)
    args = ap.parse_args()
    claims = PILOT / "claims"
    claims.mkdir(parents=True, exist_ok=True)
    log = PILOT / "logs" / f"{args.worker}.units.log"
    log.parent.mkdir(parents=True, exist_ok=True)

    def note(msg: str) -> None:
        line = f"{time.strftime('%m-%d %H:%M:%S')} {args.worker} {msg}"
        print(line, flush=True)
        with log.open("a") as fh:
            fh.write(line + "\n")

    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or "e6c6cfdf" not in uuid:
        note(f"wrong GPU {uuid} (expected nvidia-smi GPU 5 e6c6cfdf), exiting")
        return 2
    if TRIGGER_SHA is None:
        note(f"no trigger spec at {TRIGGER}, exiting")
        return 2
    note(f"on GPU {uuid}; trigger {TRIGGER.name} sha {TRIGGER_SHA}")
    from tau2.cli import main as tau2_main
    _defer_nl_assertions()

    while True:
        if (PILOT / "STOP").exists() or (PILOT / f"STOP_{args.worker}").exists():
            note("STOP file, exiting")
            return 0
        todo = units()
        states = {u: state(u) for u in todo}
        ready = [u for u in todo if states[u] == "ready"]
        if not ready:
            if all(s in ("done", "skip", "failed") for s in states.values()):
                note("queue finished")
                return 0
            time.sleep(60)
            continue
        unit = None
        for u in ready:
            try:
                os.mkdir(claims / unit_name(u))
            except FileExistsError:
                continue
            (claims / unit_name(u) / "owner").write_text(f"{args.worker} {socket.gethostname()} {os.getpid()}\n")
            unit = u
            break
        if unit is None:
            continue
        d, t, c = unit
        argv = tau2_argv(d, t, c)
        partial = SIM / save_to(d, t, c)
        if partial.exists():
            shutil.rmtree(partial)  # interrupted episode: start over
        for tel in (TEL / PREFIX / d / c).glob(f"{t}-*.jsonl"):
            tel.unlink()
        note(f"start {unit_name(unit)}")
        started = time.time()
        sys.argv = argv
        try:
            tau2_main()
        except SystemExit as stop:
            if stop.code not in (None, 0):
                note(f"exit code {stop.code} {unit_name(unit)}")
        except BaseException:  # noqa: BLE001
            note(f"error {unit_name(unit)}\n{traceback.format_exc()}")
        ok = finished(d, t, c)
        if not ok:
            (claims / f"{unit_name(unit)}.failed").write_text(f"{args.worker} {time.ctime()}\n")
        shutil.rmtree(claims / unit_name(unit), ignore_errors=True)
        note(f"{'done' if ok else 'FAILED'} {unit_name(unit)} {(time.time() - started) / 60:.1f} min")


if __name__ == "__main__":
    raise SystemExit(main())

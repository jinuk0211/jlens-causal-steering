"""Unsteered Qwen3.5-9B tau2 episodes + in-process failure-vocabulary readout (GPU 2).

The 9B weights are streamed from the Hub straight into GPU memory (the shared
disk cannot hold the 19 GB checkpoint) and serve both the agent and the
in-process user simulator (``localhf``): greedy, thinking off, the same tau2
settings as the 4B pilot's ``detect`` condition, but with no trigger, lens or
hook during generation.  After each episode the same weights re-read it for
the DB (failvocab/build.py) with the 9B J++ lens and the 9B-Base J-lens.

Run from the tau2-bench checkout:  python pool9b.py --worker g1
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import sys
import time
import traceback
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
POOL = R / "pilot9b"
OUT = R / "failvocab" / "qwen35-9b"
MODEL = "Qwen/Qwen3.5-9B"
REV = "c202236235762e1c871ad0ccb60c8ee5ba337b9a"
SNAP = "/home/project-b/LJW/.cache/huggingface/hub/models--neuronpedia--jacobian-lens/snapshots/d2527c3cdbaa60dd4b65cbca1604921f044e989a"
LENSES = [f"jpp={SNAP}/qwen3.5-9b/jpp/Salesforce-wikitext/Qwen3.5-9B_jpp_lens.pt",
          f"jlensbase={SNAP}/qwen3.5-9b-pt/jlens/Salesforce-wikitext/Qwen3.5-9B-Base_jacobian_lens.pt"]
GPU_UUID = os.environ.get("POOL9B_GPU_UUID", "e6c6cfdf")  # nvidia-smi GPU 5 (A6000); GPU 2 (A5000) was 4c593ff4
SIM = Path("data/simulations")
TEL = Path("data/jlens-telemetry")
PREFIX = "db9b"
COND = "base"

sys.path.insert(0, str(R / "failvocab"))


def save_to(domain: str, task: str) -> str:
    return f"{PREFIX}/{domain}/{COND}/task_{task}"


def tau2_argv(domain: str, task: str) -> list[str]:
    agent_args = {
        "hf_revision": REV,
        "hf_dtype": "bfloat16",
        "hf_chat_template_kwargs": {"enable_thinking": False},
        "hf_max_input_tokens": 32768,
        "hf_prefill_chunk": 4096,
        "do_sample": False,
        "max_new_tokens": 4096,
        "max_time": 300,
        "seed": 300,
        "use_cache": True,
        "jlens_mode": "off",
        "jlens_measure": False,
        "jlens_telemetry_path": str(TEL / PREFIX / domain / COND / "{task_id}-{simulation_id}.jsonl"),
    }
    return [
        "tau2", "run",
        "--domain", domain, "--task-set-name", domain, "--task-split-name", "base",
        "--task-ids", task,
        "--num-trials", "1",
        "--agent", "jlens_hf_agent",
        "--agent-llm", MODEL,
        "--agent-llm-args", json.dumps(agent_args, separators=(",", ":")),
        "--user", "user_simulator",
        "--user-llm", "localhf/qwen3.5-9b",
        "--user-llm-args", "{}",
        "--max-steps", "200",
        "--timeout", "3600",
        "--max-retries", "0",
        "--max-concurrency", "1",
        "--seed", "300",
        "--save-to", save_to(domain, task),
    ]


def sims_of(domain: str, task: str) -> list[dict]:
    path = SIM / save_to(domain, task) / "results.json"
    if not path.is_file():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("simulations") or []
    except json.JSONDecodeError:
        return []


def finished(domain: str, task: str) -> bool:
    return any((s.get("reward_info") or {}).get("reward") is not None for s in sims_of(domain, task))


def units() -> list[tuple[str, str]]:
    out = []
    for line in (POOL / "queue.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if line:
            d, t = line.split()
            out.append((d, t))
    return out


def _defer_nl_assertions() -> None:
    """Same as pilot/pool.py: no OpenAI key on this host, so the NL-assertion judge (gpt-4.1)
    cannot run live and made every retail task with nl_assertions an infra error.  Those tasks
    are scored with the NL component set to 1.0 and marked ``nl_assertions_deferred`` (the
    assertions are kept in the reward info) and graded offline from the saved trajectory.
    Tasks without nl_assertions (and all airline tasks) are evaluated by the original code."""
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
    claims = POOL / "claims"
    claims.mkdir(parents=True, exist_ok=True)
    log = POOL / "logs" / f"{args.worker}.units.log"
    log.parent.mkdir(parents=True, exist_ok=True)

    def note(msg: str) -> None:
        line = f"{time.strftime('%m-%d %H:%M:%S')} {args.worker} {msg}"
        print(line, flush=True)
        with log.open("a") as fh:
            fh.write(line + "\n")

    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or GPU_UUID not in uuid:
        note(f"wrong GPU {uuid} (expected {GPU_UUID}), exiting")
        return 2
    note(f"on GPU {uuid}")
    from tau2.cli import main as tau2_main

    _defer_nl_assertions()

    import build

    reader = roles = None
    while True:
        if (POOL / "STOP").exists() or (POOL / f"STOP_{args.worker}").exists():
            note("STOP file, exiting")
            return 0
        todo = [u for u in units() if not finished(*u) and not (claims / f"{u[0]}_{u[1]}.failed").exists()]
        unit = None
        for u in todo:
            try:
                os.mkdir(claims / f"{u[0]}_{u[1]}")
            except FileExistsError:
                continue
            (claims / f"{u[0]}_{u[1]}" / "owner").write_text(f"{args.worker} {socket.gethostname()} {os.getpid()}\n")
            unit = u
            break
        if unit is None:
            note("queue finished")
            return 0
        d, t = unit
        name = f"{d}_{t}"
        partial = SIM / save_to(d, t)
        if partial.exists():
            shutil.rmtree(partial)
        for tel in (TEL / PREFIX / d / COND).glob(f"{t}-*.jsonl"):
            tel.unlink()
        note(f"start {name}")
        started = time.time()
        sys.argv = tau2_argv(d, t)
        try:
            tau2_main()
        except SystemExit as stop:
            if stop.code not in (None, 0):
                note(f"exit code {stop.code} {name}")
        except BaseException:  # noqa: BLE001
            note(f"error {name}\n{traceback.format_exc()}")
        ok = finished(d, t)
        if not ok:
            (claims / f"{name}.failed").write_text(f"{args.worker} {time.ctime()}\n")
        shutil.rmtree(claims / name, ignore_errors=True)
        note(f"{'done' if ok else 'FAILED'} {name} {(time.time() - started) / 60:.1f} min")
        if not ok:
            continue
        # failure-vocabulary readout with the same weights
        db_started = time.time()
        try:
            from tau2.agent.jlens_backend import shared_bundle

            bundle = shared_bundle()
            if reader is None:
                reader = build.Reader(bundle.model, build.load_lenses(LENSES), offload=True)
                roles = build.Roles(bundle.tokenizer)
            for sim in sims_of(d, t):
                tel = TEL / PREFIX / d / COND / f"{t}-{sim['id']}.jsonl"
                if tel.is_file() and (sim.get("reward_info") or {}).get("reward") is not None:
                    build.build_episode(reader, roles, d, COND, t, sim, tel, OUT, chunk=2048,
                                        extra_meta={"model": f"{MODEL}@{REV}", "lens_paths": LENSES})
            note(f"db {name} {(time.time() - db_started) / 60:.1f} min")
        except BaseException:  # noqa: BLE001
            note(f"db error {name}\n{traceback.format_exc()}")
        torch.cuda.empty_cache()


if __name__ == "__main__":
    raise SystemExit(main())

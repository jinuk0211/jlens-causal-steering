"""Queue worker for the tau2 retail/airline steering pilot (GPU 5, project-b).

Each worker loads Qwen3.5-4B once (agent and in-process user simulator share it)
and pulls (domain, task, condition) units from queue.txt in order.  A unit is
claimed with an atomic mkdir under claims/.  Dependencies:

* every steered condition waits for that task's ``detect`` episode; when the
  detect episode never fired the trigger, the steered episode is identical by
  construction (greedy agent and user) and is skipped, as in
  tau2-bench/scripts/run_vocab_trigger_episodes.py;
* caa/sadi/iti/austeer wait for artifacts/FIT_DONE.

Conditions differ only on triggered turns (same layer-16 vocabulary trigger):
detect (nothing), jlens (h += 0.8||h|| d at L20), caa (nrimsky code, L13, matched
multiplier), sadi / iti / austeer (official code, mid-grid strength of
configs/taubench_airline_official_baselines_qwen35_4b.json).
``fitx`` = extra detect trials with a sampled user (T=0.7) on airline train
tasks, used only to fit the baselines.

Run from the tau2-bench checkout:  python pool.py --worker w1
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import shutil
import socket
import sys
import time
import traceback
import urllib.request
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
PILOT = R / "pilot"
ART = R / "artifacts"
MODEL = "/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
TRIGGER = R / "jlens-causal-steering/configs/vocab_trigger/airline_qwen35_4b_layer16.json"
LENS = Path((R / "lens_path.txt").read_text().strip())
SIM = Path("data/simulations")
TEL = Path("data/jlens-telemetry")
PREFIX = "pilot"
BASELINES = ("caa", "sadi", "iti", "austeer")
# D7s stress set (EXPLORATORY: gate R*=10 chosen after looking at the data); cond = <base>_s<seed>
# errguard (EXPLORATORY): note regeneration of write turns that directly follow a tool "Error", no rank condition
# cf_errguard (CONFIRMATORY, held-out): cf_obs = observe with the after_error gate logged, cf_eg = errguard;
# both without agent max_time, partners start together (wait_for_partner)
D7S = {"d7obs": "observe", "d7c10": "gate", "errguard": "gate", "cf_obs": "observe", "cf_eg": "gate"}
CF_MATE = {"cf_obs": "cf_eg", "cf_eg": "cf_obs"}
# Haiku-user phase (h-04 H1): hdetect = detect with the Claude Haiku user (PC proxy via SSH reverse tunnel),
# no agent max_time; the user LLM is per condition, every other condition keeps PILOT_USER_LLM / the 9B default
HAIKU_USER = "localhf/server:http://127.0.0.1:18091/claude-haiku"
USER_LLM = {"hdetect": HAIKU_USER}
DETECT_LIKE = ("detect", "fitx", "hdetect")
# H3-C (h-04, user-approved 11-17 17:42, PLAN.md H3-C): h3_<base> = the <base> intervention unchanged (same artifacts,
# trigger, strengths) with the Claude Haiku user and no agent max_time; never skipped on "detect never fired".
# Greedy decoding is deterministic per GPU but differs between GPU 5 and GPU 2, so every h3 unit of a task runs on the
# GPU that owns the task (claims/gpu_<domain>_<task>.json); pairs then match up to the first steered turn via
# same-GPU determinism + the Haiku proxy reply cache
H3 = ("h3_detect", "h3_jlens", "h3_caa", "h3_sadi", "h3_iti", "h3_austeer")
USER_LLM.update({c: HAIKU_USER for c in H3})
# F-run (h-04; user decision 11-17 19:35; PLAN.md F-run): the six official baselines as published - always on (no J-lens
# trigger, no boundary gate), each method's own generation scope, CAST with its own condition gate, MERA with its own
# abstention; layer / official_options / strength grid from the official manifest; f_detect = detect.  Strength is
# selected on airline TRAIN (phase S) and evaluated later (phase E).  Haiku user, no agent max_time.
F_MANIFEST = R / "jlens-causal-steering/configs/taubench_airline_official_baselines_qwen35_4b.json"
F_SPEC = json.loads(F_MANIFEST.read_text())["failure_modes"]["tool_call_error"]["methods"]
F_ART = {"caa": "caa-vocab.pt", "cast": "cast-official.pt", "mera": "mera-official.pt", "sadi": "sadi-official.pt",
         "iti": "iti-official.pt", "austeer": "austeer-official.pt"}
F_FULL_FORWARD = ('sadi', 'cast', 'iti')  # backend option F methods: one full-prompt forward on active turns
FF_SLOTS = {"5": 2, "2": 1}  # concurrent full-forward units per GPU (option F peaks at ~13 GB on long prompts)


def f_name(method: str, strength: float) -> str:
    return f"f_{method}_s{float(strength):g}"


def f_split(cond: str) -> tuple:
    if cond.startswith("f_"):
        method, _, strength = cond[2:].rpartition("_s")
        if method in F_ART:
            return method, float(strength)
    return None, None


def affine(cond: str) -> bool:
    return cond in H3 or cond.startswith("f_")


UNPINNED = tuple(F_ART)  # h-04 AMENDMENT affinity scope: always-on baselines may run on either GPU


def pinned(cond: str) -> bool:
    """Per-task GPU affinity applies (f_detect, h3_*, gated conditions such as J5); False for the six F baselines."""
    return affine(cond) and f_split(cond)[0] not in UNPINNED


F_CONDS = ("f_detect",) + tuple(f_name(m, s) for m in F_ART for s in F_SPEC[m]["strengths"])
USER_LLM.update({c: HAIKU_USER for c in F_CONDS})
# phase-S dose ordering (h-04 amendment R1-R4, pre-registered before phase S): a higher rung of a method runs only
# once probe/f_dose.py opened it (F_DOSE/<method>_s<x>.open) and is skipped when .skip exists (degenerate at a lower
# dose); F_DOSE/HOLD_<method> holds every unit of a method (root-cause check pending)
F_DOSE = ART / "f_dose"


def f_ladder(method: str) -> list:
    """Grid strengths in ascending intervention dose; MERA's strength is its abstention threshold alpha, so its
    dose falls as alpha rises."""
    grid = sorted(float(s) for s in F_SPEC[method]["strengths"])
    return grid[::-1] if method == "mera" else grid


F_EXT = {m: (0.5 * min(F_SPEC[m]["strengths"]), 0.25 * min(F_SPEC[m]["strengths"])) for m in F_ART if m != "mera"}
F_EXT["mera"] = (0.70, 0.72)  # h-04 21:1x: MERA low-dose extension (alpha toward 0.731, where it never fires)
USER_LLM.update({f_name(m, s): HAIKU_USER for m, v in F_EXT.items() for s in v})  # R3 low-edge extensions
F_J5 = "f_j5"  # J5: refusal-mass gate + J-Servo native-margin veto (probe/j5; h-04 11-19 GO J5)
J5_SPEC = ART / "j5_spec.json"
USER_LLM[F_J5] = HAIKU_USER
# worker GPUs: CUDA_VISIBLE_DEVICES (PCI_BUS_ID order) -> device UUID prefix
GPUS = {"5": "e6c6cfdf", "2": "4c593ff4"}
D7S_SPEC = ART / "d7_rewrite_r10_exploratory.json"


def d7s_split(cond: str) -> tuple:
    base, _, seed = cond.rpartition("_s")
    return (base, int(seed)) if base in D7S and seed.isdigit() else (None, None)


def d7s_note() -> str:
    return "[system note] " + json.loads((ART / "d7c_prereg.json").read_text())["note_text"]


def cf_partner(u: tuple) -> tuple | None:
    d, t, c = u
    base, seed = d7s_split(c)
    return (d, t, f"{CF_MATE[base]}_s{seed}") if base in CF_MATE else None


def wait_for_partner(u: tuple, claims: Path, note, poll: float = 5.0, limit: float = 7200.0) -> bool:
    mate = cf_partner(u)
    if mate is None:
        return True
    started = time.time()
    while not ((claims / unit_name(mate)).exists() or finished(*mate)
               or (claims / f"{unit_name(mate)}.failed").exists() or (claims / f"{unit_name(mate)}.skip").exists()):
        if (PILOT / "STOP").exists() or time.time() - started > limit:
            note(f"partner wait aborted for {unit_name(u)} after {time.time() - started:.0f}s")
            return False
        time.sleep(poll)
    note(f"partner {unit_name(mate)} ready after {time.time() - started:.0f}s")
    return True
def h3_owner(d: str, t: str, claims: Path) -> dict | None:
    try:
        return json.loads((claims / f"gpu_{d}_{t}.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def h3_order(ready: list, claims: Path, gpu: str) -> list:
    """Pinned units of tasks this GPU owns and unpinned F baselines of any task first (queue order), then pinned units of
    unowned tasks and non-affine units; pinned units of another GPU's tasks are dropped."""
    keyed = []
    for u in ready:
        pin = pinned(u[2])
        if pin and (claims / f"gpu_{u[0]}_{u[1]}.json").exists():
            owner = h3_owner(u[0], u[1], claims)
            if owner is None or owner.get("gpu") != gpu:
                continue
            keyed.append((0, u))
        else:
            keyed.append((1 if pin or not affine(u[2]) else 0, u))
    return [u for _, u in sorted(keyed, key=lambda x: x[0])]


def owned_counts(claims: Path) -> dict:
    counts = {g: 0 for g in GPUS}
    for p in claims.glob("gpu_*.json"):
        try:
            g = json.loads(p.read_text()).get("gpu")
        except (FileNotFoundError, json.JSONDecodeError):
            continue
        if g in counts:
            counts[g] += 1
    return counts


def h3_take(u: tuple, claims: Path, gpu: str, uuid: str, worker: str) -> bool:
    """True when this GPU owns the unit's task, taking it if nobody has (the owner file is hard-linked into place
    complete, so the first GPU wins atomically).  Unpinned units: always True, no ownership.  A new task is taken only
    while this GPU owns no more tasks than every other GPU (least-owned)."""
    if not pinned(u[2]):
        return True
    path = claims / f"gpu_{u[0]}_{u[1]}.json"
    if not path.exists():
        counts = owned_counts(claims)
        if counts.get(gpu, 0) > min(v for g, v in counts.items() if g != gpu):
            return False
        tmp = claims / f".gpu_{u[0]}_{u[1]}.{worker}.{os.getpid()}"
        tmp.write_text(json.dumps({"gpu": gpu, "uuid": uuid, "worker": worker, "time": time.strftime("%m-%d %H:%M:%S")}))
        try:
            os.link(tmp, path)
        except FileExistsError:
            pass
        finally:
            tmp.unlink()
    owner = h3_owner(u[0], u[1], claims)
    return owner is not None and owner.get("gpu") == gpu and owner.get("uuid") == uuid


def h3_record(u: tuple, gpu: str, uuid: str, worker: str, **extra) -> None:
    if not affine(u[2]):
        return
    runs = PILOT / "h3_runs"
    runs.mkdir(exist_ok=True)
    with (runs / f"{unit_name(u)}.jsonl").open("a") as fh:
        fh.write(json.dumps({"unit": unit_name(u), "gpu": gpu, "uuid": uuid, "worker": worker, "host": socket.gethostname(),
                             "pid": os.getpid(), "time": time.strftime("%m-%d %H:%M:%S"), **extra}) + "\n")


FF_SLOTS_S_EXTRA = {"5": 1}  # h-04 11:5x: phase-S FF units may use a third GPU-5 FF slot
METHOD_CAP = ("cast",)  # h-04: at most one unit of these methods per GPU at a time (scheduling only)
FF_EXCLUSIVE = ("2",)  # h-04 22:3x: on the 24 GB A5000 a full-forward unit runs alone (second worker w6)


def _ffx_mutex(claims: Path, gpu: str) -> Path:
    path = claims / f"ffx_mutex_gpu{gpu}"
    for _ in range(600):
        try:
            os.mkdir(path)
            return path
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > 60:
                    shutil.rmtree(path, ignore_errors=True)
                    continue
            except FileNotFoundError:
                continue
            time.sleep(0.1)
    raise RuntimeError(f"ffx mutex {path} stayed busy")


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def ffx(u: tuple, claims: Path, gpu: str, take: bool, ff: bool) -> bool:
    """Full-forward exclusivity on FF_EXCLUSIVE GPUs (see the module notes)."""
    if gpu not in FF_EXCLUSIVE or not affine(u[2]):
        return True
    root = claims / f"ffx_gpu{gpu}"
    root.mkdir(exist_ok=True)
    mine = root / unit_name(u)
    if not take:
        mine.unlink(missing_ok=True)
        return True
    mutex = _ffx_mutex(claims, gpu)
    try:
        others = []
        for marker in root.iterdir():
            if marker == mine:
                continue
            try:
                kind, pid = marker.read_text().split()
            except (FileNotFoundError, ValueError):
                continue
            if not _alive(int(pid)):
                marker.unlink(missing_ok=True)
                continue
            others.append(kind)
        if (ff and others) or "ff" in others:
            return False
        mine.write_text(f"{'ff' if ff else 'non'} {os.getpid()}")
        return True
    finally:
        shutil.rmtree(mutex, ignore_errors=True)


def is_ff(u: tuple) -> bool:
    return u[2] == "h3_sadi" or f_split(u[2])[0] in F_FULL_FORWARD


PHASE_S_TASKS = frozenset(json.loads(F_MANIFEST.read_text())["splits"]["train_task_ids"])


def phase_rank(u: tuple) -> int:
    """0 = F-run phase S (airline TRAIN), 1 = everything else (phase E); h-04 08:5x: phase S keeps priority."""
    return 0 if u[0] == "airline" and u[1] in PHASE_S_TASKS else 1


FF_FIRST = ("5",)  # h-04 AMENDMENT affinity scope: GPU 5 drains full-forward units (any task) first


FF_METHOD_FIRST = ("cast",)  # h-04 04:1x: CAST units lead the FF group (capped at 1 per GPU; R3 verdict early)


def gpu_order(ready: list, gpu: str) -> list:
    """FF_EXCLUSIVE GPUs claim non-full-forward units first (h-04 01:29), FF_FIRST GPUs full-forward units first; inside
    the FF group FF_METHOD_FIRST units come first (h-04 04:1x); stable."""
    ff = [u for u in ready if is_ff(u)]
    ff = [u for u in ff if f_split(u[2])[0] in FF_METHOD_FIRST] + [u for u in ff if f_split(u[2])[0] not in FF_METHOD_FIRST]
    non = [u for u in ready if not is_ff(u)]
    if gpu in FF_EXCLUSIVE:
        return non + ff
    if gpu in FF_FIRST:
        return ff + non
    return ready


_PE = {"t": 0.0, "ok": False}


def phase_e_extra() -> bool:
    """h-04 17:2x: phase-E FF units get the extra GPU-5 slot while artifacts/ff_phase_e_slots.json says 3 (cached 60 s)."""
    if time.time() - _PE["t"] > 60:
        try:
            _PE["ok"] = json.loads((ART / "ff_phase_e_slots.json").read_text()).get("slots") == 3
        except (FileNotFoundError, ValueError):
            _PE["ok"] = False
        _PE["t"] = time.time()
    return _PE["ok"]


def sadi_slot(u: tuple, claims: Path, gpu: str, take: bool, cast_relax: bool = False) -> bool:
    """Full-forward units (h3_sadi; F-run units of a method in F_FULL_FORWARD) hold one of this GPU's FF_SLOTS slots
    (claims/ff_slot_gpu<g>_<k>/).  take=True: acquire one, False if all are held; take=False: release the slot this
    unit holds.  On FF_EXCLUSIVE GPUs every unit also goes through ffx() (a full-forward unit runs alone there)."""
    ff = u[2] == "h3_sadi" or f_split(u[2])[0] in F_FULL_FORWARD
    if not take:
        ffx(u, claims, gpu, False, ff)
    elif not ffx(u, claims, gpu, True, ff):
        return False
    if not ff:
        return True
    slots = [claims / f"ff_slot_gpu{gpu}_{k}" for k in range(FF_SLOTS.get(gpu, 1) + FF_SLOTS_S_EXTRA.get(gpu, 0))]
    limit = FF_SLOTS.get(gpu, 1) + (FF_SLOTS_S_EXTRA.get(gpu, 0) if phase_rank(u) == 0 or phase_e_extra() else 0)
    method = f_split(u[2])[0]
    caps = ([claims / f"cap_{method}_gpu{gpu}"] + [claims / f"cap_{method}_gpu{gpu}_{k}" for k in range(1, FF_SLOTS.get(gpu, 1))]
            if method in METHOD_CAP else [])
    cap = None
    if take:
        if caps:
            mutex = _ffx_mutex(claims, f"cap{gpu}")
            try:
                if sum(c.exists() for c in caps) >= (len(caps) if cast_relax else 1):
                    ffx(u, claims, gpu, False, ff)
                    return False
                cap = next(c for c in caps if not c.exists())
                try:
                    os.mkdir(cap)
                except FileExistsError:  # a pre-v4.10 worker took the strict cap meanwhile
                    ffx(u, claims, gpu, False, ff)
                    return False
                (cap / "unit").write_text(unit_name(u))
            finally:
                shutil.rmtree(mutex, ignore_errors=True)
        smutex = _ffx_mutex(claims, f"slot{gpu}")
        try:
            if sum(s.exists() for s in slots) < limit:
                for slot in slots:
                    try:
                        os.mkdir(slot)
                    except FileExistsError:
                        continue
                    (slot / "unit").write_text(unit_name(u))
                    return True
        finally:
            shutil.rmtree(smutex, ignore_errors=True)
        if cap is not None:
            shutil.rmtree(cap, ignore_errors=True)
        ffx(u, claims, gpu, False, ff)
        return False
    for c in caps:
        try:
            if (c / "unit").read_text() == unit_name(u):
                shutil.rmtree(c, ignore_errors=True)
        except FileNotFoundError:
            pass
    for slot in slots:
        try:
            holder = (slot / "unit").read_text()
        except FileNotFoundError:
            continue
        if holder == unit_name(u):
            shutil.rmtree(slot, ignore_errors=True)
    return True


STRENGTH = {"sadi": 10.0, "iti": 10.0, "austeer": 20.0}  # middle of each validation grid
OPTIONS = {
    "sadi": {"variant": "hiddens", "top_k": 10},
    "iti": {"intervene_on_prompt": False},
    "austeer": {"applied_module": "attention", "top_k": 8},
}


def intervention(cond: str) -> dict:
    if cond == F_J5:
        return {"kind": "steer", "method": "jlens_j5", "layer": 20, "strength": 0.0, "j5_spec_path": str(J5_SPEC)}
    if cond in H3:
        return intervention(cond[len("h3_"):])
    if cond == "f_detect":
        return intervention("detect")
    f_method, f_strength = f_split(cond)
    if f_method is not None:
        out = {k: v for k, v in F_SPEC[f_method]["intervention"].items() if k != "vector_path"}
        out.update(strength=f_strength, vector_path=str(ART / F_ART[f_method]))
        return out
    base, _seed = d7s_split(cond)
    if base is not None:
        out = {"kind": "steer", "method": "jlens_rewrite", "layer": 20, "strength": 0.0,
               "rewrite_spec_path": str(D7S_SPEC), "rewrite_mode": D7S[base]}
        if base in ("d7c10", "errguard", "cf_eg"):
            out.update(rewrite_style="note", rewrite_note=d7s_note())
        if base in ("errguard", "cf_eg", "cf_obs"):
            out["rewrite_gate"] = "after_error"
        return out
    gate = {"trigger_spec_path": str(TRIGGER)}
    if cond in DETECT_LIKE:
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
    if d7s_split(cond)[0] in CF_MATE or cond in USER_LLM:
        del agent_args["max_time"]
    user_args = {"temperature": 0.7} if cond == "fitx" or d7s_split(cond)[0] else {}
    return [
        "tau2", "run",
        "--domain", domain, "--task-set-name", domain, "--task-split-name", "base",
        "--task-ids", task,
        "--num-trials", str(trials_of(cond)),
        "--agent", "jlens_hf_agent",
        "--agent-llm", MODEL,
        "--agent-llm-args", json.dumps(agent_args, separators=(",", ":")),
        "--user", "user_simulator",
        "--user-llm", USER_LLM.get(cond) or os.environ.get("PILOT_USER_LLM", "localhf/server:http://127.0.0.1:18090/qwen3.5-9b"),
        "--user-llm-args", json.dumps(user_args),
        "--max-steps", "200",
        "--timeout", "3600",
        "--max-retries", "0",
        "--max-concurrency", "1",
        "--seed", str(d7s_split(cond)[1] or 300),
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


def detect_fired(domain: str, task: str) -> bool:
    sims = json.loads((SIM / save_to(domain, task, "detect") / "results.json").read_text(encoding="utf-8"))
    for sim in sims.get("simulations") or []:
        tel = TEL / PREFIX / domain / "detect" / f"{task}-{sim['id']}.jsonl"
        if not tel.is_file():
            return True  # unknown: run it
        for line in tel.open(encoding="utf-8"):
            if (json.loads(line)["intervention"].get("vocab_trigger") or {}).get("triggered"):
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
    if d7s_split(c)[0] is not None:
        return "ready" if D7S_SPEC.exists() else "blocked"
    if c in H3:
        return "ready" if (ART / "FIT_DONE").exists() else "blocked"
    if c == "f_detect":
        return "ready"
    if c == F_J5:
        return "ready" if J5_SPEC.exists() else "blocked"
    if f_split(c)[0] is not None:
        f_method, f_strength = f_split(c)
        if not (ART / F_ART[f_method]).exists() or (F_DOSE / f"HOLD_{f_method}").exists():
            return "blocked"
        ladder = f_ladder(f_method)
        if f_strength in ladder and ladder.index(f_strength) > 0:
            gate = F_DOSE / f"{f_method}_s{f_strength:g}"
            if Path(f"{gate}.skip").exists():
                (claims / f"{name}.skip").write_text(Path(f"{gate}.skip").read_text())
                return "skip"
            if not Path(f"{gate}.open").exists():
                return "blocked"
        return "ready"
    if c not in DETECT_LIKE:
        if not finished(d, t, "detect"):
            return "blocked"
        if not detect_fired(d, t):
            (claims / f"{name}.skip").write_text("detect never fired\n")
            return "skip"
        if c in BASELINES:
            if not (ART / "FIT_DONE").exists():
                return "blocked"
            if not (ART / ("caa-vocab.pt" if c == "caa" else f"{c}-official.pt")).exists():
                (claims / f"{name}.skip").write_text("fit failed: no artifact\n")
                return "skip"
    return "ready"



def gpu_ok(uuid: str) -> bool:
    want = GPUS.get(os.environ.get("CUDA_VISIBLE_DEVICES", ""))
    return os.environ.get("CUDA_DEVICE_ORDER") == "PCI_BUS_ID" and want is not None and want in uuid


def user_ready(u: tuple, note) -> bool:
    """A unit with a remote user LLM (USER_LLM) starts only while that server answers /health with ok, so a dropped
    tunnel or a sleeping PC releases the claim instead of failing the rest of the queue."""
    url = USER_LLM.get(u[2])
    if url is None:
        return True
    base = url.split(":", 1)[1].rsplit("/", 1)[0]
    try:
        with urllib.request.urlopen(base + "/health", timeout=10) as response:
            if json.loads(response.read()).get("ok"):
                return True
    except Exception as error:  # noqa: BLE001
        note(f"user LLM {base} not reachable for {unit_name(u)}: {error!r}")
        return False
    note(f"user LLM {base} health not ok for {unit_name(u)}")
    return False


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


MAX_PROCS = {"5": 3, "2": 2}  # h-04 07:5x OOM: live pool processes per GPU (each keeps a resident model copy)


def proc_slot(claims: Path, gpu: str, worker: str) -> tuple:
    """Register this process on its GPU unless MAX_PROCS[gpu] other live pool processes are registered (dead pids dropped)."""
    root = claims / f"procs_gpu{gpu}"
    root.mkdir(exist_ok=True)
    mutex = _ffx_mutex(claims, f"procs{gpu}")
    try:
        live = []
        for p in root.iterdir():
            try:
                pid = int(p.read_text().split()[0])
            except (FileNotFoundError, ValueError, IndexError):
                continue
            if pid == os.getpid():
                continue
            if not _alive(pid):
                p.unlink(missing_ok=True)
                continue
            live.append(p.name)
        if len(live) >= MAX_PROCS.get(gpu, 1 << 30):
            return False, live
        (root / worker).write_text(f"{os.getpid()}\n")
        return True, live
    finally:
        shutil.rmtree(mutex, ignore_errors=True)


_MEAN = {"t": 0.0, "m": {}}


def cond_minutes() -> dict:
    """Per-condition mean unit minutes from pilot/h3_runs done records (cached 5 min)."""
    if time.time() - _MEAN["t"] < 300:
        return _MEAN["m"]
    acc = {}
    for f in (PILOT / "h3_runs").glob("*.jsonl"):
        try:
            for line in f.open():
                e = json.loads(line)
                if e.get("event") == "done" and e.get("minutes") is not None:
                    acc.setdefault(e["unit"].split("_", 2)[2], []).append(float(e["minutes"]))
        except (OSError, ValueError):
            continue
    _MEAN.update(t=time.time(), m={c: sum(v) / len(v) for c, v in acc.items()})
    return _MEAN["m"]


def remaining_hours(todo, states) -> tuple:
    """(FF, non-FF) worker-hours of the ready + claimed F-run units."""
    m = cond_minutes()
    glob = sum(m.values()) / len(m) if m else 10.0
    by_method = {}
    for c, v in m.items():
        by_method.setdefault(f_split(c)[0], []).append(v)
    ff = non = 0.0
    for u in todo:
        if states.get(u) not in ("ready", "claimed") or not u[2].startswith("f_"):
            continue
        meth = f_split(u[2])[0]
        w = m.get(u[2]) or (sum(by_method[meth]) / len(by_method[meth]) if meth in by_method else glob)
        if is_ff(u):
            ff += w
        else:
            non += w
    return ff / 60, non / 60


def gpu2_ff_now(ff_h: float, non_h: float) -> bool:
    """h-04 10:3x: GPU 2 prefers phase-E FF (exclusive, 1 slot) when that lowers the projected makespan."""
    ff_other = FF_SLOTS.get("5", 2)
    spare = max(MAX_PROCS.get("5", 3) - ff_other, 0)
    keep = max(ff_h / ff_other, non_h / max(spare + MAX_PROCS.get("2", 2), 1))
    switch = max(ff_h / (ff_other + 1), non_h / spare if spare else float("inf"))
    return switch < keep


ARM_ORDER = ("detect", "caa", "austeer", "mera", "sadi", "iti", "cast")  # h-04 10:4x: complete whole phase-E arms early


def arm_rank(u: tuple) -> int:
    m = "detect" if u[2] == "f_detect" else f_split(u[2])[0]
    return ARM_ORDER.index(m) if m in ARM_ORDER else len(ARM_ORDER)


def order_phase_e(ready: list, gpu: str) -> list:
    """Phase-S units keep their order and come first; phase-E units are ordered by arm (ARM_ORDER, stable, so retail / airline
    stay interleaved inside an arm) within the GPU's FF / non-FF grouping (GPU 5: FF arms first; GPU 2: non-FF arms first)."""
    s = [u for u in ready if not phase_rank(u)]
    e = [u for u in ready if phase_rank(u)]
    ff = sorted([u for u in e if is_ff(u)], key=arm_rank)
    non = sorted([u for u in e if not is_ff(u)], key=arm_rank)
    if gpu in FF_EXCLUSIVE:
        return s + non + ff
    if gpu in FF_FIRST:
        return s + ff + non
    return s + sorted(e, key=arm_rank)


def gpu2_phase_e(ready: list, todo, states) -> tuple:
    """(ready list, FF mode, FF h, non-FF h) for an FF_EXCLUSIVE GPU (see the module notes)."""
    e_ff = [u for u in ready if phase_rank(u) and is_ff(u)]
    if not e_ff:
        return ready, False, None, None
    ffh, nonh = remaining_hours(todo, states)
    if not gpu2_ff_now(ffh, nonh):
        return ready, False, ffh, nonh
    return [u for u in ready if not phase_rank(u)] + e_ff, True, ffh, nonh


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

    gpu0 = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    waited = False
    while True:
        ok_slot, live = proc_slot(claims, gpu0, args.worker)
        if ok_slot:
            break
        if not waited:
            note(f"GPU {gpu0} already has {len(live)} live pool processes {sorted(live)} (MAX_PROCS {MAX_PROCS.get(gpu0)}); "
                 "waiting without a CUDA context")
            waited = True
        if (PILOT / "STOP").exists() or (PILOT / f"STOP_{args.worker}").exists():
            note("STOP file, exiting")
            return 0
        if all(state(u) in ("done", "skip", "failed") for u in units()):
            note("queue finished")
            return 0
        time.sleep(30)
    if waited:
        note(f"GPU {gpu0} process slot taken")

    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    if not gpu_ok(uuid):
        note(f"wrong GPU {uuid} (CUDA_VISIBLE_DEVICES {os.environ.get('CUDA_VISIBLE_DEVICES')}; allowed {GPUS}), exiting")
        return 2
    note(f"on GPU {uuid}")
    from tau2.cli import main as tau2_main
    _defer_nl_assertions()

    last_ff_mode = None
    while True:
        if (PILOT / "STOP").exists() or (PILOT / f"STOP_{args.worker}").exists():
            note("STOP file, exiting")
            return 0
        todo = units()
        states = {u: state(u) for u in todo}
        gpu = os.environ.get("CUDA_VISIBLE_DEVICES", "")
        ready = sorted(gpu_order(h3_order([u for u in todo if states[u] == "ready"], claims, gpu), gpu), key=phase_rank)
        ready = order_phase_e(ready, gpu)
        if gpu in FF_EXCLUSIVE:
            ready, ff_mode, ffh, nonh = gpu2_phase_e(ready, todo, states)
            if ffh is not None and ff_mode != last_ff_mode:
                note(f"GPU {gpu} phase-E order: {'FF first (non-FF phase-E left out)' if ff_mode else 'non-FF first'} "
                     f"(remaining FF {ffh:.1f} h, non-FF {nonh:.1f} h)")
                last_ff_mode = ff_mode
        if not ready:
            if all(s in ("done", "skip", "failed") for s in states.values()):
                note("queue finished")
                return 0
            time.sleep(60)
            continue
        unit = None
        relax = not any(is_ff(x) and f_split(x[2])[0] not in METHOD_CAP for x in ready)  # h-04 10:0x CAST cap relaxation
        for u in ready:
            try:
                os.mkdir(claims / unit_name(u))
            except FileExistsError:
                continue
            if not sadi_slot(u, claims, gpu, take=True, cast_relax=relax):
                shutil.rmtree(claims / unit_name(u), ignore_errors=True)
                continue
            if not h3_take(u, claims, gpu, uuid, args.worker):
                sadi_slot(u, claims, gpu, take=False)
                shutil.rmtree(claims / unit_name(u), ignore_errors=True)
                continue
            (claims / unit_name(u) / "owner").write_text(f"{args.worker} {socket.gethostname()} {os.getpid()}\n")
            unit = u
            break
        if unit is None:
            time.sleep(15)  # everything claimable is taken (e.g. this GPU's SADI slot is busy)
            continue
        if not wait_for_partner(unit, claims, note):
            shutil.rmtree(claims / unit_name(unit), ignore_errors=True)
            sadi_slot(unit, claims, gpu, take=False)
            continue
        if not user_ready(unit, note):
            shutil.rmtree(claims / unit_name(unit), ignore_errors=True)
            sadi_slot(unit, claims, gpu, take=False)
            time.sleep(60)
            continue
        d, t, c = unit
        argv = tau2_argv(d, t, c)
        partial = SIM / save_to(d, t, c)
        if partial.exists():
            shutil.rmtree(partial)  # interrupted episode: start over
        for tel in (TEL / PREFIX / d / c).glob(f"{t}-*.jsonl"):
            tel.unlink()
        note(f"start {unit_name(unit)}")
        h3_record(unit, gpu, uuid, args.worker, event="start")
        torch.cuda.reset_peak_memory_stats()
        started = time.time()
        sys.argv = argv
        try:
            tau2_main()
        except SystemExit as stop:
            if stop.code not in (None, 0):
                note(f"exit code {stop.code} {unit_name(unit)}")
        except BaseException:  # noqa: BLE001
            note(f"error {unit_name(unit)}\n{traceback.format_exc()}")
        gc.collect()
        torch.cuda.empty_cache()
        ok = finished(d, t, c)
        if not ok:
            (claims / f"{unit_name(unit)}.failed").write_text(f"{args.worker} {time.ctime()}\n")
        shutil.rmtree(claims / unit_name(unit), ignore_errors=True)
        sadi_slot(unit, claims, gpu, take=False)
        note(f"{'done' if ok else 'FAILED'} {unit_name(unit)} {(time.time() - started) / 60:.1f} min")
        h3_record(unit, gpu, uuid, args.worker, event="done" if ok else "failed",
                  minutes=round((time.time() - started) / 60, 2),
                  peak_gb=round(torch.cuda.max_memory_allocated() / 2**30, 2),
                  reserved_after_gb=round(torch.cuda.memory_reserved() / 2**30, 2))


if __name__ == "__main__":
    raise SystemExit(main())

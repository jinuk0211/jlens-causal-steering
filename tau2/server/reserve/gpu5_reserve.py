#!/usr/bin/env python3
"""GPU 5 reservation runner for tau2-steer (everything stays under /home/project-b/LJW).

Starts the jobs in JOBS on nvidia-smi GPU 5 (RTX A6000, UUID e6c6cfdf), each once, first-fit
in list order.  The pilot keeps priority:
  * pilot gate - nothing starts until the pilot's final steered queue is installed (whoever
                 installs it touches pilot/FINAL_QUEUE) and no pilot chain step (fit, residuals,
                 probe, rescore, switch) is running.  After that, jobs take the memory the pilot
                 workers free as the queue drains.
  * units gate - db4b also waits until every detect/fitx unit in pilot/queue.txt is finished,
                 so one pass covers every unsteered pilot episode.
  * memory     - free memory on the job's GPU >= need + MARGIN, at most one launch per GPU per SETTLE seconds.
  * 9b-g2 runs on nvidia-smi GPU 2 (A5000, UUID 4c593ff4; the user re-allowed GPU 2 for 9B) at any time.
                 A job marked like=<other> needs at least 1.05 x the other job's observed peak.
Control files in reserve/:  HOLD = start nothing new,  GO = ignore the pilot gate.
Files: reserve/gpu5.log (this runner), reserve/logs/<job>.log, reserve/state.json.
Usage: gpu5_reserve.py [--status]
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
D = R / "reserve"
STATE = D / "state.json"
PYV = f"{R}/.venv/bin/python"
GPU_PREFIX = "GPU-e6c6cfdf"   # nvidia-smi GPU 5, RTX A6000 (pilot GPU)
GPU2_PREFIX = "GPU-4c593ff4"  # nvidia-smi GPU 2, RTX A5000 (user re-allowed it for 9B, 11-16 19:0x)
POLL = 120
MARGIN = 2500  # MiB left free for the running workers' KV growth
SETTLE = 900  # s between launches, so a new job's model load shows up in memory first
SNAP = ("/home/project-b/LJW/.cache/huggingface/hub/models--neuronpedia--jacobian-lens/snapshots/"
        "d2527c3cdbaa60dd4b65cbca1604921f044e989a")
M4 = ("/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/"
      "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
ENV = f"source {R}/env.sh && export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=5 && cd {R}/tau2-bench"
DB4B = (f"nice -n 5 {PYV} {R}/failvocab/build.py --model-dir {M4}"
        f" --lens jlens=$(cat {R}/lens_path.txt) jpp={SNAP}/qwen3.5-4b/jpp/Salesforce-wikitext/Qwen3.5-4B_jpp_lens.pt"
        " --sim-root data/simulations/pilot --tel-root data/jlens-telemetry/pilot --conds detect fitx"
        f" --out {R}/failvocab/qwen35-4b"
        f" --trigger {R}/jlens-causal-steering/configs/vocab_trigger/airline_qwen35_4b_layer16.json"
        " --gpu-uuid e6c6cfdf"
        # then refresh db.sqlite + report.md (CPU only, ~3 min; command from the failvocab session)
        f" && nice -n 10 {PYV} {R}/failvocab/stats.py {R}/failvocab/qwen35-4b --tokenizer {M4}")
JOBS = [
    # 4B failure-vocab DB over every unsteered pilot episode (build.py skips episodes already built)
    # early: may run while the steered queue is still waiting (only needs the finished detect/fitx episodes)
    {"name": "db4b", "need": 12500, "units": True, "early": True, "cmd": f"{ENV} && {DB4B}"},
    # Qwen3.5-9B unsteered episodes + their DB (pilot9b/queue.txt), two workers
    # h1 also runs early (GPU idle while the steered queue waits); once pilot/FINAL_QUEUE appears it is
    # preempted (pilot9b/STOP_h1: exits after its current unit) and relaunched when the pilot queue drains
    {"name": "9b-h1", "need": 23000, "units": False, "early": True, "preempt": "h1", "tail": True,
     "cmd": f"{ENV} && export RESERVED=1 && exec bash {R}/failvocab/worker9b.sh h1"},
    {"name": "9b-h2", "need": 23000, "units": False, "like": "9b-h1", "tail": True,
     "cmd": f"{ENV} && export RESERVED=1 && exec bash {R}/failvocab/worker9b.sh h2"},
    # one 9B worker on GPU 2 (A5000, 24 GB), independent of the pilot: runs until the 9B queue is done
    {"name": "9b-g2", "gpu": GPU2_PREFIX, "need": 20000, "units": False, "anytime": True,
     "cmd": f"{ENV} && export RESERVED=1 GPU9B=2 && exec bash {R}/failvocab/worker9b.sh g2"},
    # 9B db.sqlite + report.md once the GPU 2 worker is done and no 9B worker is left (CPU only)
    {"name": "9b-stats", "need": 0, "units": False, "cpu": True, "after": ["9b-g2"], "idle": "failvocab/pool9b.py",
     "cmd": f"{ENV} && exec nice -n 10 {PYV} {R}/failvocab/stats.py {R}/failvocab/qwen35-9b --tokenizer "
            "/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-9B/snapshots/"
            "c202236235762e1c871ad0ccb60c8ee5ba337b9a"},
]
CHAIN = ("fit_chain.sh", "fit_baselines.py", "residuals.py", "run_probe.sh", "vocab_trigger_probe.py",
         "rescore.py", "switch.sh")
UNITS_LEFT = r'''
import sys; sys.path.insert(0, "/home/project-b/LJW/tau2-steer/pilot")
import pool
c = pool.PILOT / "claims"
left = [u for u in pool.units() if u[2] in ("detect", "fitx") and not pool.finished(*u)
        and not (c / f"{pool.unit_name(u)}.failed").exists() and not (c / f"{pool.unit_name(u)}.skip").exists()]
print(len(left))
'''
UNCLAIMED = r'''
import sys; sys.path.insert(0, "/home/project-b/LJW/tau2-steer/pilot")
import pool
c = pool.PILOT / "claims"
n = 0
for u in pool.units():
    name = pool.unit_name(u)
    if (c / f"{name}.skip").exists() or (c / f"{name}.failed").exists() or (c / name).exists():
        continue
    if not pool.finished(*u):
        n += 1
print(n)
'''


def log(msg: str) -> None:
    print(f"{time.strftime('%m-%d %H:%M:%S')} {msg}", flush=True)


def run(args: list[str], **kw) -> str:
    return subprocess.run(args, capture_output=True, text=True, **kw).stdout


def gpu() -> tuple[dict[str, int], dict[int, int]]:
    """free MiB per GPU uuid prefix we use, and used MiB per pid on those GPUs"""
    free: dict[str, int] = {}
    for line in run(["nvidia-smi", "--query-gpu=uuid,memory.total,memory.used",
                     "--format=csv,noheader,nounits"]).splitlines():
        u, tot, used = (x.strip() for x in line.split(","))
        for g in (GPU_PREFIX, GPU2_PREFIX):
            if u.startswith(g):
                free[g] = int(tot) - int(used)
    apps = {}
    for line in run(["nvidia-smi", "--query-compute-apps=gpu_uuid,pid,used_memory",
                     "--format=csv,noheader,nounits"]).splitlines():
        parts = [x.strip() for x in line.split(",")]
        if (len(parts) == 3 and parts[0].startswith((GPU_PREFIX, GPU2_PREFIX)) and parts[1].isdigit()
                and parts[2].isdigit()):
            apps[int(parts[1])] = int(parts[2])
    return free, apps


def procs() -> tuple[dict[int, str], dict[int, int]]:
    """cmdline and parent of every live process of this user"""
    uid = os.getuid()
    cmd, parent = {}, {}
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            if p.stat().st_uid != uid:
                continue
            stat = (p / "stat").read_text()
            fields = stat[stat.rindex(")") + 2:].split()
            if fields[0] == "Z":
                continue
            parent[int(p.name)] = int(fields[1])
            cmd[int(p.name)] = (p / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
        except (OSError, ValueError, IndexError):
            continue
    return cmd, parent


def tree(root: int, parent: dict[int, int]) -> set[int]:
    out = {root}
    grew = True
    while grew:
        grew = False
        for pid, pp in parent.items():
            if pp in out and pid not in out:
                out.add(pid)
                grew = True
    return out


def chain_busy(cmd: dict[int, str]) -> list[str]:
    me = os.getpid()
    return [c for pid, c in cmd.items() if pid != me and any(k in c for k in CHAIN)]


def pilot_gate(cmd: dict[int, str]) -> tuple[bool, str]:
    if (D / "GO").exists():
        return True, "GO file"
    busy = chain_busy(cmd)
    if busy:
        return False, f"pilot chain step running: {busy[0][:90]}"
    if not (R / "pilot" / "FINAL_QUEUE").exists():
        return False, "waiting for the pilot's final steered queue (pilot/FINAL_QUEUE)"
    return True, "final queue installed, no chain step running"


def count(snippet: str) -> int | None:
    try:
        out = run([PYV, "-c", snippet], cwd=R / "tau2-bench", timeout=180).strip().splitlines()
        return int(out[-1])
    except Exception:  # noqa: BLE001
        return None


def units_left() -> int | None:
    return count(UNITS_LEFT)


def main() -> int:
    status = "--status" in sys.argv
    (D / "logs").mkdir(parents=True, exist_ok=True)
    st: dict = json.loads(STATE.read_text()) if STATE.exists() else {}
    save = lambda: STATE.write_text(json.dumps(st, indent=1))  # noqa: E731
    kids: dict[str, subprocess.Popen] = {}
    streak = 0
    last_line, last_time = None, 0.0
    if not status:
        log(f"runner start pid {os.getpid()}; jobs {[j['name'] for j in JOBS]}")
    while True:
        cmd, parent = procs()
        free, apps = gpu()
        for name, rec in st.items():
            if rec.get("end") is not None:
                continue
            p = kids.get(name)
            rc = p.poll() if p is not None else (None if rec["pid"] in cmd else "?")
            if rc is None:
                mem = sum(apps.get(pid, 0) for pid in tree(rec["pid"], parent))
                rec["peak"] = max(rec.get("peak", 0), mem)
            else:
                rec["end"], rec["rc"] = time.strftime("%m-%d %H:%M:%S"), rc
                if not status:
                    log(f"{name} finished rc={rc} peak {rec.get('peak', 0)} MiB")
        final = (R / "pilot" / "FINAL_QUEUE").exists()
        if not status:
            # a preempted run is archived under name@start, so the job is pending again (relaunch at the tail)
            for name in [k for k, r in st.items() if "@" not in k and r.get("preempted") and r.get("end") is not None]:
                st[f"{name}@{st[name]['start']}"] = st.pop(name)
                log(f"{name}: preempted run archived; relaunches when the pilot queue drains")
            if final:
                for j in JOBS:
                    rec = st.get(j["name"])
                    if (j.get("preempt") and rec and rec.get("end") is None and rec.get("phase") == "early"
                            and not rec.get("preempted")):
                        (R / "pilot9b" / f"STOP_{j['preempt']}").touch()
                        rec["preempted"] = time.strftime("%m-%d %H:%M:%S")
                        log(f"final queue installed: preempting {j['name']} (pilot9b/STOP_{j['preempt']}; "
                            "it exits after its current unit)")
            save()
        pending = [j for j in JOBS if j["name"] not in st]
        if not pending and all(r.get("end") is not None for r in st.values()):
            if status:
                print("all reserved jobs finished:", json.dumps(st))
            else:
                log("ALL_DONE")
            return 0
        ok, why = pilot_gate(cmd)
        # "early" jobs (db4b) skip the final-queue wait but never start next to a chain step
        early = (D / "GO").exists() or not chain_busy(cmd)
        streak = streak + 1 if early else 0
        left = units_left() if early and any(j["units"] for j in pending) else None
        unclaimed = count(UNCLAIMED) if final and ok and any(j.get("tail") for j in pending) else None
        if status:
            print(f"free MiB {free} | pilot gate: {'open' if ok else 'closed'} ({why}) | "
                  f"detect/fitx units left: {left} | HOLD={(D / 'HOLD').exists()} GO={(D / 'GO').exists()}")
            for j in JOBS:
                rec = st.get(j["name"])
                print(f"  {j['name']:6s} need {j['need']} MiB: " +
                      ("pending" if rec is None else json.dumps({k: rec.get(k) for k in ("pid", "start", "end", "rc", "peak")})))
            return 0
        if (D / "HOLD").exists():
            line = "HOLD file"
        elif not early or streak < 2:
            line = why
        else:
            line = None
            for j in pending:
                g = j.get("gpu", GPU_PREFIX)
                since = time.time() - max([r.get("t0", 0) for r in st.values() if r.get("gpu", GPU_PREFIX) == g] + [0])
                if not j.get("cpu") and since < SETTLE:
                    line = f"{j['name']}: settling after the last launch on {g} ({since / 60:.0f} min)"
                    continue
                if j.get("idle") and any(j["idle"] in c for c in cmd.values()):
                    line = f"{j['name']} waits until no {j['idle']} process is left"
                    continue
                early_phase = (bool(j.get("early")) and not final) or bool(j.get("anytime"))
                if not early_phase and not ok:
                    line = f"{j['name']}: {why}"
                    continue
                if not early_phase and j.get("tail") and unclaimed != 0:
                    line = f"{j['name']} waits for the pilot queue to drain ({unclaimed} unclaimed units)"
                    continue
                need = j["need"]
                if j.get("like"):
                    peaks = [r.get("peak", 0) for k, r in st.items() if k.split("@")[0] == j["like"]]
                    if peaks:
                        need = max(need, int(max(peaks) * 1.05))
                if j["units"] and left != 0:
                    line = f"{j['name']} waits for detect/fitx units ({left} left)"
                    continue
                if any(st.get(a, {}).get("end") is None for a in j.get("after", [])):
                    line = f"{j['name']} waits for {', '.join(j['after'])}"
                    continue
                if not j.get("cpu") and free.get(g, -1) < need + MARGIN:
                    line = f"{j['name']} needs {need}+{MARGIN} MiB, {g} has {free.get(g)}"
                    continue
                if j.get("preempt"):
                    (R / "pilot9b" / f"STOP_{j['preempt']}").unlink(missing_ok=True)
                lf = open(D / "logs" / f"{j['name']}.log", "a")
                p = subprocess.Popen(["bash", "-c", j["cmd"]], stdout=lf, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, start_new_session=True)
                kids[j["name"]] = p
                st[j["name"]] = {"pid": p.pid, "start": time.strftime("%m-%d %H:%M:%S"), "t0": time.time(),
                                 "end": None, "need": need, "phase": "early" if early_phase else "tail", "gpu": g}
                save()
                log(f"launched {j['name']} pid {p.pid} on {g} (free {free.get(g)} MiB, need {need})")
                line = None
                break
        if line is not None and (line != last_line or time.time() - last_time > 1800):
            log(f"waiting: {line}")
            last_line, last_time = line, time.time()
        time.sleep(POLL)


if __name__ == "__main__":
    raise SystemExit(main())

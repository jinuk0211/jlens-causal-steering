"""Pool v4.7 (process cap per GPU + empty_cache between units) tests (CPU): tmp_f47/pool.py vs live v4.6 pilot/pool.py.
Unit checks of proc_slot() (cap, dead pids dropped, own re-registration) and a simulation with FOUR GPU-5 workers + one GPU-2
worker: exactly one GPU-5 worker waits (MAX_PROCS 3) and runs nothing, at most 3 GPU-5 units at once, every unit once,
empty_cache called after every unit, nothing left behind.  Run from tau2-bench/ with CUDA_VISIBLE_DEVICES= .
Prints POOL_F47_TESTS PASS."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
UUID = {"5": "e6c6cfdf-7256-4b93-c0e4-461f39682ec2", "2": "4c593ff4-fcc4-39c9-d7b4-981dabee1cb3"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = load("pool_v46", R / "pilot/pool.py")
new = load("pool_v47", R / "tmp_f47/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
check(all(new.pinned(u[2]) == old.pinned(u[2]) for u in units), "pinned() unchanged")
mix = [("airline", "1", "f_sadi_s5"), ("airline", "1", "f_caa_s1"), ("airline", "3", "f_cast_s0.5"), ("airline", "2", "f_detect")]
check(all(new.gpu_order(mix, g) == old.gpu_order(mix, g) for g in ("2", "5")), "gpu_order unchanged")
check(new.MAX_PROCS == {"5": 3, "2": 2}, "MAX_PROCS GPU 5: 3, GPU 2: 2")

sleepers = [subprocess.Popen(["sleep", "120"]) for _ in range(3)]
dead = subprocess.Popen(["true"])
dead.wait()
try:
    with tempfile.TemporaryDirectory() as tmp:
        cl = Path(tmp)
        root = cl / "procs_gpu5"
        root.mkdir()
        for w, p in zip(("w1", "w2", "w3"), sleepers):
            (root / w).write_text(f"{p.pid}\n")
        ok, live = new.proc_slot(cl, "5", "w4")
        check(ok is False and sorted(live) == ["w1", "w2", "w3"] and not (root / "w4").exists(), "GPU 5: 4th process refused")
        (root / "w3").write_text(f"{dead.pid}\n")
        ok, live = new.proc_slot(cl, "5", "w4")
        check(ok is True and not (root / "w3").exists() and (root / "w4").read_text().strip() == str(os.getpid()),
              "dead pid dropped, 4th process registers")
        ok, _ = new.proc_slot(cl, "5", "w4")
        check(ok is True, "own entry does not count against itself")
        check(new.proc_slot(cl, "2", "w5")[0] and new.proc_slot(cl, "7", "wx")[0], "GPU 2 / unknown GPU independent")
        check(not (cl / "ffx_mutex_gpuprocs5").exists(), "mutex released")
finally:
    for p in sleepers:
        p.kill()


def sim():
    tmp = Path(tempfile.mkdtemp(prefix="sim_f47_"))
    for sub in ("claims", "logs", "f_dose"):
        (tmp / sub).mkdir()
    tasks = [str(900 + i) for i in range(6)]
    for i, t in enumerate(tasks):
        g = "2" if i % 2 else "5"
        (tmp / "claims" / f"gpu_airline_{t}.json").write_text(json.dumps({"gpu": g, "uuid": UUID[g], "worker": "pre", "time": "x"}))
    lines = [f"airline {t} {c}\n" for t in tasks for c in ("f_detect", "f_sadi_s5", "f_iti_s5", "f_caa_s0.5", "f_austeer_s10")]
    lines += [f"airline {t} f_cast_s0.5\n" for t in tasks]
    (tmp / "queue.txt").write_text("".join(lines))
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", SIM_POOL_DIR="tmp_f47", SIM_FF="/f_sadi_,/f_cast_,/f_iti_")
    procs = []
    for w, g in (("w1", "5"), ("w2", "5"), ("w3", "5"), ("w4", "5"), ("w5", "2")):
        procs.append((w, subprocess.Popen([sys.executable, str(R / "probe/sim_pool_h3.py"), w, str(tmp)],
                                          env=dict(env, CUDA_VISIBLE_DEVICES=g), stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True)))
        time.sleep(0.2)
    outs = {w: p.communicate(timeout=1200)[0] for w, p in procs}
    ok = all(p.returncode == 0 for _, p in procs) and all("queue finished" in o for o in outs.values())
    if not ok:
        print({w: o[-800:] for w, o in outs.items()})
    iv = []
    for ln in (tmp / "intervals.txt").read_text().splitlines():
        if ln.strip():
            g, ff, a, b, s = ln.split()
            iv.append({"gpu": g, "ff": int(ff), "a": float(a), "b": float(b), "cond": s.split("/")[-2],
                       "task": s.split("/")[-1].replace("task_", "")})
    cleared = (tmp / "empty_cache.txt").read_text().count("\n") if (tmp / "empty_cache.txt").exists() else 0
    keep = {"ffx_gpu2", "ffx_gpu5", "procs_gpu5", "procs_gpu2"}
    left = [p.name for p in (tmp / "claims").iterdir() if p.is_dir() and p.name not in keep]
    left += [p.name for p in (tmp / "claims" / "ffx_gpu2").iterdir()] if (tmp / "claims" / "ffx_gpu2").exists() else []
    shutil.rmtree(tmp, ignore_errors=True)
    return ok, iv, outs, cleared, left, len(lines)


def max_conc(rows):
    pts = sorted([(r["a"], 1) for r in rows] + [(r["b"], -1) for r in rows], key=lambda p: (p[0], p[1]))
    best = cur = 0
    for _, d in pts:
        cur += d
        best = max(best, cur)
    return best


ok, iv, outs, cleared, left, n = sim()
check(ok, "sim: 5 workers exit 0 with queue finished")
check(len(iv) == n and len({(r["task"], r["cond"]) for r in iv}) == n, f"sim: all {n} units ran exactly once ({len(iv)})")
waiting = [w for w, o in outs.items() if "waiting without a CUDA context" in o]
ran = {w: o.count(" start ") for w, o in outs.items()}
check(len(waiting) == 1 and waiting[0] in ("w1", "w2", "w3", "w4") and ran[waiting[0]] == 0,
      f"sim: exactly one GPU-5 worker waited and ran nothing (waiting {waiting}, starts {ran})")
check(max_conc([r for r in iv if r["gpu"] == "5"]) <= 3, f"sim: at most 3 GPU-5 units at once ({max_conc([r for r in iv if r['gpu'] == '5'])})")
check(all(max_conc([r for r in iv if r["gpu"] == g and r["cond"].startswith("f_cast")]) <= 1 for g in ("2", "5")),
      "sim: at most 1 CAST per GPU at once")
check(cleared == n, f"sim: empty_cache after every unit ({cleared}/{n})")
check(not left, f"sim: no leftover claims/slots/caps ({left})")
print("POOL_F47_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

"""Pool v4.8 (phase S before phase E) tests (CPU): tmp_f48/pool.py vs live v4.7 pilot/pool.py.
Unit checks of phase_rank() / the claim order and a simulation with phase S units (airline TRAIN tasks) and phase E units
(retail + airline held-out, unowned) on w2 + w3 (GPU 5) and w5 + w6 (GPU 2): no phase E unit starts before the last start of
a phase S unpinned non-FF unit (those are never refused), every unit once, f_detect on its owner GPU, phase-E task ownership
balanced, <= 1 CAST per GPU, no GPU-2 FF overlap, nothing left.  The same simulation on live v4.7 is printed (info).
Run from tau2-bench/ with CUDA_VISIBLE_DEVICES= .  Prints POOL_F48_TESTS PASS."""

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


old = load("pool_v47", R / "pilot/pool.py")
new = load("pool_v48", R / "tmp_f48/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


man = json.loads(new.F_MANIFEST.read_text())
train = man["splits"]["train_task_ids"]
held = man["splits"]["validation_task_ids"] + man["splits"]["evaluation_task_ids"]
units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
check(new.MAX_PROCS == old.MAX_PROCS and new.FF_SLOTS == old.FF_SLOTS and new.METHOD_CAP == old.METHOD_CAP, "caps unchanged")
check(all(new.phase_rank(("airline", t, "f_detect")) == 0 for t in train)
      and all(new.phase_rank(("airline", t, "f_detect")) == 1 for t in held)
      and new.phase_rank(("retail", train[0], "f_caa_s1")) == 1, "phase_rank: airline TRAIN 0, held-out + retail 1")
mix = [("retail", "3", "f_sadi_s5"), ("airline", train[0], "f_caa_s1"), ("retail", "4", "f_cast_s0.5"),
       ("airline", train[1], "f_sadi_s10"), ("airline", held[0], "f_detect"), ("airline", train[2], "f_cast_s0.25")]
order5 = sorted(new.gpu_order(mix, "5"), key=new.phase_rank)
order2 = sorted(new.gpu_order(mix, "2"), key=new.phase_rank)
check(order5 == [mix[5], mix[3], mix[1], mix[2], mix[0], mix[4]], "GPU 5: S cast, S FF, S non-FF, E cast, E FF, E non-FF")
check(order2 == [mix[1], mix[5], mix[3], mix[4], mix[2], mix[0]], "GPU 2: S non-FF, S cast, S FF, E non-FF, E cast, E FF")


def sim(pool_dir):
    tmp = Path(tempfile.mkdtemp(prefix="sim_f48_"))
    for sub in ("claims", "logs", "f_dose"):
        (tmp / sub).mkdir()
    s_tasks = train[:6]
    for i, t in enumerate(s_tasks):
        g = "2" if i % 2 else "5"
        (tmp / "claims" / f"gpu_airline_{t}.json").write_text(json.dumps({"gpu": g, "uuid": UUID[g], "worker": "pre", "time": "x"}))
    e_tasks = [("retail", str(i)) for i in range(5)] + [("airline", t) for t in held[:3]]
    lines = [f"airline {t} {c}\n" for t in s_tasks for c in ("f_detect", "f_caa_s0.5", "f_sadi_s5", "f_austeer_s10", "f_cast_s0.5")]
    lines += [f"{d} {t} {c}\n" for d, t in e_tasks for c in ("f_detect", "f_caa_s0.5", "f_iti_s5", "f_mera_s0.661")]
    (tmp / "queue.txt").write_text("".join(lines))
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", SIM_POOL_DIR=pool_dir, SIM_FF="/f_sadi_,/f_cast_,/f_iti_")
    procs = []
    for w, g in (("w2", "5"), ("w3", "5"), ("w5", "2"), ("w6", "2")):
        procs.append(subprocess.Popen([sys.executable, str(R / "probe/sim_pool_h3.py"), w, str(tmp)],
                                      env=dict(env, CUDA_VISIBLE_DEVICES=g), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      text=True))
        time.sleep(0.2)
    outs = [p.communicate(timeout=1200)[0] for p in procs]
    ok = all(p.returncode == 0 for p in procs) and all("queue finished" in o for o in outs)
    if not ok:
        print(outs[0][-1500:])
    iv = []
    for ln in (tmp / "intervals.txt").read_text().splitlines():
        if ln.strip():
            g, ff, a, b, s = ln.split()
            p = s.split("/")
            iv.append({"gpu": g, "ff": int(ff), "a": float(a), "b": float(b), "dom": p[-3], "cond": p[-2],
                       "task": p[-1].replace("task_", "")})
    owners = {p.name[len("gpu_"):-5]: json.loads(p.read_text())["gpu"] for p in (tmp / "claims").glob("gpu_*.json")}
    keep = {"ffx_gpu2", "ffx_gpu5", "procs_gpu5", "procs_gpu2"}
    left = [p.name for p in (tmp / "claims").iterdir() if p.is_dir() and p.name not in keep]
    left += [p.name for p in (tmp / "claims" / "ffx_gpu2").iterdir()] if (tmp / "claims" / "ffx_gpu2").exists() else []
    shutil.rmtree(tmp, ignore_errors=True)
    return ok, iv, owners, left, len(lines), set(s_tasks)


def max_conc(rows):
    pts = sorted([(r["a"], 1) for r in rows] + [(r["b"], -1) for r in rows], key=lambda p: (p[0], p[1]))
    best = cur = 0
    for _, d in pts:
        cur += d
        best = max(best, cur)
    return best


def early(iv, s_tasks):
    s_non = [r["a"] for r in iv if r["dom"] == "airline" and r["task"] in s_tasks and r["cond"] in ("f_caa_s0.5", "f_austeer_s10")]
    return sum(r["a"] < max(s_non) for r in iv if not (r["dom"] == "airline" and r["task"] in s_tasks))


ok, iv, owners, left, n, s_tasks = sim("tmp_f48")
check(ok, "sim v4.8: 4 workers exit 0 with queue finished")
check(len(iv) == n and len({(r["dom"], r["task"], r["cond"]) for r in iv}) == n, f"sim v4.8: all {n} units ran exactly once ({len(iv)})")
e = early(iv, s_tasks)
check(e == 0, f"sim v4.8: phase E units started before the last phase-S unpinned non-FF start: {e}")
check(all(r["gpu"] == owners[f"{r['dom']}_{r['task']}"] for r in iv if r["cond"] == "f_detect"), "sim v4.8: f_detect on owner GPU")
e_own = [g for k, g in owners.items() if not (k.startswith("airline_") and k[len("airline_"):] in s_tasks)]
check(len(e_own) == 8 and abs(e_own.count("2") - e_own.count("5")) <= 1,
      f"sim v4.8: phase-E task ownership balanced (GPU 2 {e_own.count('2')}, GPU 5 {e_own.count('5')})")
check(all(max_conc([r for r in iv if r["gpu"] == g and r["cond"].startswith("f_cast")]) <= 1 for g in ("2", "5")), "sim v4.8: <= 1 CAST per GPU")
g2 = [r for r in iv if r["gpu"] == "2"]
bad = [(x["cond"], y["cond"]) for i, x in enumerate(g2) for y in g2[i + 1:] if (x["ff"] or y["ff"]) and x["a"] < y["b"] and y["a"] < x["b"]]
check(not bad, f"sim v4.8: no GPU-2 FF overlap ({bad[:3]})")
check(not left, f"sim v4.8: no leftover claims ({left})")
ok_o, iv_o, _, _, _, s_o = sim("pilot")
print(f"info sim live v4.7: phase E units started before the last phase-S unpinned non-FF start: {early(iv_o, s_o)}")
print("POOL_F48_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

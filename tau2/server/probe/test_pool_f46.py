"""Pool v4.6 (CAST first inside the FF group) tests (CPU): tmp_f46/pool.py vs live v4.5 pilot/pool.py.
Unit checks of gpu_order() and a simulation shaped like the live queue (sadi/iti/caa/f_detect per task, f_cast_s0.5 appended
at the tail) with w1 + w2 on GPU 5 and w5 on GPU 2: CAST units start early (before the last sadi/iti start) instead of at the
end, <= 1 CAST per GPU, <= 2 FF on GPU 5, no GPU-2 FF overlap, f_detect on its owner GPU, every unit once, nothing left.
The same simulation on the live v4.5 is printed for comparison (info).  Run from tau2-bench/ with CUDA_VISIBLE_DEVICES= .
Prints POOL_F46_TESTS PASS."""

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


old = load("pool_v45", R / "pilot/pool.py")
new = load("pool_v46", R / "tmp_f46/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
check(all(new.pinned(u[2]) == old.pinned(u[2]) for u in units), "pinned() unchanged")
check(new.FF_EXCLUSIVE == old.FF_EXCLUSIVE and new.FF_SLOTS == old.FF_SLOTS and new.METHOD_CAP == old.METHOD_CAP
      and new.FF_FIRST == old.FF_FIRST, "FF_EXCLUSIVE / FF_SLOTS / METHOD_CAP / FF_FIRST unchanged")
mix = [("airline", "1", "f_sadi_s5"), ("airline", "1", "f_caa_s1"), ("airline", "2", "f_iti_s10"),
       ("airline", "2", "f_detect"), ("airline", "3", "f_cast_s0.5"), ("airline", "4", "f_sadi_s10"), ("airline", "5", "f_cast_s0.5")]
check(new.gpu_order(mix, "5") == [mix[4], mix[6], mix[0], mix[2], mix[5], mix[1], mix[3]], "GPU 5: cast FF, other FF, non-FF")
check(new.gpu_order(mix, "2") == [mix[1], mix[3], mix[4], mix[6], mix[0], mix[2], mix[5]], "GPU 2: non-FF, cast FF, other FF")
check(new.gpu_order([u for u in mix if "cast" not in u[2]], "5") == old.gpu_order([u for u in mix if "cast" not in u[2]], "5"),
      "without CAST units the order equals v4.5")


def sim(pool_dir):
    tmp = Path(tempfile.mkdtemp(prefix="sim_f46_"))
    for sub in ("claims", "logs", "f_dose"):
        (tmp / sub).mkdir()
    tasks = [str(900 + i) for i in range(6)]
    for i, t in enumerate(tasks):
        g = "2" if i % 2 else "5"
        (tmp / "claims" / f"gpu_airline_{t}.json").write_text(json.dumps({"gpu": g, "uuid": UUID[g], "worker": "pre", "time": "x"}))
    lines = [f"airline {t} {c}\n" for t in tasks for c in ("f_detect", "f_sadi_s5", "f_iti_s5", "f_caa_s0.5")]
    lines += [f"airline {t} f_cast_s0.5\n" for t in tasks]
    (tmp / "queue.txt").write_text("".join(lines))
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", SIM_POOL_DIR=pool_dir, SIM_FF="/f_sadi_,/f_cast_,/f_iti_")
    procs = []
    for w, g in (("w1", "5"), ("w2", "5"), ("w5", "2")):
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
            iv.append({"gpu": g, "ff": int(ff), "a": float(a), "b": float(b), "cond": s.split("/")[-2],
                       "task": s.split("/")[-1].replace("task_", "")})
    owners = {p.name[len("gpu_airline_"):-5]: json.loads(p.read_text())["gpu"] for p in (tmp / "claims").glob("gpu_*.json")}
    left = [p.name for p in (tmp / "claims").iterdir() if p.is_dir() and p.name != "ffx_gpu2"]
    left += [p.name for p in (tmp / "claims" / "ffx_gpu2").iterdir()] if (tmp / "claims" / "ffx_gpu2").exists() else []
    shutil.rmtree(tmp, ignore_errors=True)
    return ok, iv, owners, left, len(lines)


def max_conc(rows):
    pts = sorted([(r["a"], 1) for r in rows] + [(r["b"], -1) for r in rows], key=lambda p: (p[0], p[1]))
    best = cur = 0
    for _, d in pts:
        cur += d
        best = max(best, cur)
    return best


def early(iv):
    si = [r["a"] for r in iv if r["cond"] in ("f_sadi_s5", "f_iti_s5")]
    return sum(r["a"] < max(si) for r in iv if r["cond"] == "f_cast_s0.5")


ok, iv, owners, left, n = sim("tmp_f46")
check(ok, "sim v4.6: 3 workers exit 0 with queue finished")
check(len(iv) == n and len({(r["task"], r["cond"]) for r in iv}) == n, f"sim v4.6: all {n} units ran exactly once ({len(iv)})")
e = early(iv)
check(e >= 4, f"sim v4.6: {e}/6 CAST units started before the last sadi/iti start (CAST no longer waits for the tail)")
check(all(max_conc([r for r in iv if r["gpu"] == g and r["cond"].startswith("f_cast")]) <= 1 for g in ("2", "5")),
      "sim v4.6: at most 1 CAST unit per GPU at once")
check(max_conc([r for r in iv if r["gpu"] == "5" and r["ff"]]) <= 2, "sim v4.6: GPU 5 at most 2 FF units at once")
g2 = [r for r in iv if r["gpu"] == "2"]
bad = [(x["cond"], y["cond"]) for i, x in enumerate(g2) for y in g2[i + 1:] if (x["ff"] or y["ff"]) and x["a"] < y["b"] and y["a"] < x["b"]]
check(not bad, f"sim v4.6: no GPU-2 FF unit overlapped another GPU-2 unit ({bad[:3]})")
check(all(r["gpu"] == owners[r["task"]] for r in iv if r["cond"] == "f_detect"), "sim v4.6: f_detect ran on its owner GPU")
check(not left, f"sim v4.6: no leftover claims/slots/caps/markers ({left})")
ok_o, iv_o, _, _, _ = sim("pilot")
print(f"info sim live v4.5: {early(iv_o)}/6 CAST units started before the last sadi/iti start")
print("POOL_F46_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

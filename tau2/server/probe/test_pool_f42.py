"""Pool v4.2 (full-forward exclusivity on GPU 2) tests (CPU): tmp_f42/pool.py vs live v4.1 pilot/pool.py.
Unit checks of ffx() and a 3-worker simulation (w5, w6 on GPU 2, w1 on GPU 5) that records every unit's run interval:
on GPU 2 no full-forward unit may overlap any other unit; everything runs exactly once; no markers / mutex / claims left.
Run from tau2-bench/ with CUDA_VISIBLE_DEVICES= .  Prints POOL_F42_TESTS PASS."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = load("pool_v41", R / "pilot/pool.py")
new = load("pool_v42", R / "tmp_f42/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) for u in units), f"all {len(units)} queued units: argv unchanged")
check(new.FF_EXCLUSIVE == ("2",) and new.FF_SLOTS == old.FF_SLOTS, "FF_EXCLUSIVE GPU 2, slots unchanged")

with tempfile.TemporaryDirectory() as tmp:
    cl = Path(tmp)
    ff1, ff2 = ("airline", "1", "f_sadi_s5"), ("airline", "2", "f_cast_s1")
    n1, n2, n3 = ("airline", "3", "f_caa_s0.5"), ("airline", "4", "f_detect"), ("airline", "5", "f_mera_s0.661")
    check(new.sadi_slot(n1, cl, "2", True) and new.sadi_slot(n2, cl, "2", True), "GPU 2: two non-FF units share the GPU")
    check(new.sadi_slot(ff1, cl, "2", True) is False and not list(cl.glob("ff_slot_gpu2_*")),
          "GPU 2: FF refused while non-FF units run (no slot taken)")
    new.sadi_slot(n1, cl, "2", False)
    new.sadi_slot(n2, cl, "2", False)
    check(not list((cl / "ffx_gpu2").iterdir()), "markers released")
    check(new.sadi_slot(ff1, cl, "2", True) is True and len(list(cl.glob("ff_slot_gpu2_*"))) == 1, "GPU 2: FF alone -> runs")
    check(new.sadi_slot(n3, cl, "2", True) is False, "GPU 2: non-FF refused while FF runs")
    check(new.sadi_slot(ff2, cl, "2", True) is False, "GPU 2: second FF refused")
    new.sadi_slot(ff1, cl, "2", False)
    check(not list(cl.glob("ff_slot_gpu2_*")) and not list((cl / "ffx_gpu2").iterdir()), "FF release frees slot + marker")
    (cl / "ffx_gpu2" / "airline_9_f_caa_s1").write_text("non 999999999")
    check(new.sadi_slot(ff2, cl, "2", True) is True and not (cl / "ffx_gpu2" / "airline_9_f_caa_s1").exists(),
          "stale marker of a dead pid dropped")
    new.sadi_slot(ff2, cl, "2", False)
    check(new.sadi_slot(ff1, cl, "5", True) and new.sadi_slot(n1, cl, "5", True) and not (cl / "ffx_gpu5").exists(),
          "GPU 5 unaffected (no exclusivity)")
    check(not (cl / "ffx_mutex_gpu2").exists(), "mutex released")

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "claims").mkdir()
    (tmp / "logs").mkdir()
    (tmp / "f_dose").mkdir()
    conds = ["f_detect", "f_caa_s0.5", "f_cast_s1", "f_mera_s0.661", "f_sadi_s5", "f_iti_s5", "f_austeer_s10"]
    tasks = [("airline", str(900 + i)) for i in range(6)]
    (tmp / "queue.txt").write_text("".join(f"{d} {t} {c}\n" for d, t in tasks for c in conds))
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", SIM_POOL_DIR="tmp_f42", SIM_FF="/f_sadi_,/f_cast_,/f_iti_")
    procs = []
    for w, g in (("w5", "2"), ("w6", "2"), ("w1", "5")):
        procs.append(subprocess.Popen([sys.executable, str(R / "probe/sim_pool_h3.py"), w, str(tmp)],
                                      env=dict(env, CUDA_VISIBLE_DEVICES=g), stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True))
        time.sleep(0.2)
    outs = [p.communicate(timeout=900)[0] for p in procs]
    check(all(p.returncode == 0 for p in procs) and all("queue finished" in o for o in outs),
          f"sim: 3 workers exit 0 with queue finished ({[p.returncode for p in procs]})")
    if not all(p.returncode == 0 for p in procs):
        print(outs[0][-1500:])
    iv = [ln.split() for ln in (tmp / "intervals.txt").read_text().splitlines() if ln.strip()]
    g2 = [(int(ff), float(a), float(b), s) for g, ff, a, b, s in iv if g == "2"]
    overlaps = [(x[3], y[3]) for i, x in enumerate(g2) for y in g2[i + 1:]
                if (x[0] or y[0]) and x[1] < y[2] and y[1] < x[2]]
    shared = [(x[3], y[3]) for i, x in enumerate(g2) for y in g2[i + 1:] if not x[0] and not y[0] and x[1] < y[2] and y[1] < x[2]]
    check(len(iv) == len(tasks) * len(conds), f"sim: all {len(tasks) * len(conds)} units ran once ({len(iv)})")
    check(sum(f for f, *_ in g2) > 0 and not overlaps, f"sim: GPU 2 ran {sum(f for f, *_ in g2)} FF units, none overlapping "
                                                         f"another GPU-2 unit (violations {overlaps[:3]})")
    check(len(shared) > 0, f"sim: GPU 2 non-FF units did share the GPU ({len(shared)} overlapping pairs) -> w6 adds throughput")
    left = [p.name for p in (tmp / "claims").iterdir() if p.is_dir() and p.name != "ffx_gpu2"]
    check(not left and not list((tmp / "claims" / "ffx_gpu2").iterdir()), f"sim: no leftover claims/slots/markers ({left})")
print("POOL_F42_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

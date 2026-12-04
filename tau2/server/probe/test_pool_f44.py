"""Pool v4.4 (GPU 2 claims non-FF first) tests (CPU): tmp_f44/pool.py vs live v4.3 pilot/pool.py.
Unit checks of ff_last() and a 3-worker simulation (w5, w6 on GPU 2, w1 on GPU 5): on GPU 2 no full-forward unit starts
before the last non-FF GPU-2 unit has started, no FF unit overlaps another GPU-2 unit, every unit runs once on one GPU per
task, nothing is left behind.  The same simulation on the live v4.3 is printed for comparison (info, not gating).
Run from tau2-bench/ with CUDA_VISIBLE_DEVICES= .  Prints POOL_F44_TESTS PASS."""

import importlib.util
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


old = load("pool_v43", R / "pilot/pool.py")
new = load("pool_v44", R / "tmp_f44/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
check(new.FF_EXCLUSIVE == old.FF_EXCLUSIVE and new.FF_SLOTS == old.FF_SLOTS and new.METHOD_CAP == old.METHOD_CAP,
      "FF_EXCLUSIVE / FF_SLOTS / METHOD_CAP unchanged")
mix = [("airline", "1", "f_sadi_s5"), ("airline", "1", "f_caa_s1"), ("airline", "2", "f_cast_s1"),
       ("airline", "2", "f_detect"), ("airline", "3", "f_iti_s5"), ("airline", "3", "f_mera_s0.331"), ("airline", "4", "h3_sadi")]
check(new.ff_last(mix, "2") == [mix[1], mix[3], mix[5], mix[0], mix[2], mix[4], mix[6]], "GPU 2: non-FF first, stable order")
check(new.ff_last(mix, "5") == mix, "GPU 5: order unchanged")
check([new.is_ff(u) for u in mix] == [True, False, True, False, True, False, True], "is_ff = sadi/cast/iti/h3_sadi")


def sim(pool_dir):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for sub in ("claims", "logs", "f_dose"):
            (tmp / sub).mkdir()
        conds = ["f_sadi_s5", "f_detect", "f_cast_s1", "f_caa_s0.5", "f_iti_s5", "f_mera_s0.661", "f_austeer_s10"]
        tasks = [("airline", str(900 + i)) for i in range(6)]
        (tmp / "queue.txt").write_text("".join(f"{d} {t} {c}\n" for d, t in tasks for c in conds))
        env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", SIM_POOL_DIR=pool_dir, SIM_FF="/f_sadi_,/f_cast_,/f_iti_")
        procs = []
        for w, g in (("w5", "2"), ("w6", "2"), ("w1", "5")):
            procs.append(subprocess.Popen([sys.executable, str(R / "probe/sim_pool_h3.py"), w, str(tmp)],
                                          env=dict(env, CUDA_VISIBLE_DEVICES=g), stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True))
            time.sleep(0.2)
        outs = [p.communicate(timeout=900)[0] for p in procs]
        ok = all(p.returncode == 0 for p in procs) and all("queue finished" in o for o in outs)
        if not ok:
            print(outs[0][-1500:])
        iv = [ln.split() for ln in (tmp / "intervals.txt").read_text().splitlines() if ln.strip()]
        left = [p.name for p in (tmp / "claims").iterdir() if p.is_dir() and p.name != "ffx_gpu2"]
        left += [p.name for p in (tmp / "claims" / "ffx_gpu2").iterdir()] if (tmp / "claims" / "ffx_gpu2").exists() else []
        return ok, iv, len(tasks) * len(conds), left


def stats(iv):
    g2 = [(int(ff), float(a), float(b), s) for g, ff, a, b, s in iv if g == "2"]
    non = [a for ff, a, b, s in g2 if not ff]
    ffs = [a for ff, a, b, s in g2 if ff]
    early = sum(a < max(non) for a in ffs) if non and ffs else 0
    overlaps = [(x[3], y[3]) for i, x in enumerate(g2) for y in g2[i + 1:] if (x[0] or y[0]) and x[1] < y[2] and y[1] < x[2]]
    gpus = {}
    for g, ff, a, b, s in iv:
        gpus.setdefault(s.split("/")[-1], set()).add(g)
    return len(non), len(ffs), early, overlaps, [t for t, gs in gpus.items() if len(gs) > 1]


ok, iv, n, left = sim("tmp_f44")
non, ffs, early, overlaps, mixed = stats(iv)
check(ok, "sim v4.4: 3 workers exit 0 with queue finished")
check(len(iv) == n, f"sim v4.4: all {n} units ran once ({len(iv)})")
check(non > 0 and ffs > 0 and early == 0, f"sim v4.4: GPU 2 ran {non} non-FF + {ffs} FF units; FF units started before the "
                                          f"last non-FF start: {early}")
check(not overlaps, f"sim v4.4: no GPU-2 FF unit overlapped another GPU-2 unit ({overlaps[:3]})")
check(not mixed, f"sim v4.4: every task ran on one GPU ({mixed[:3]})")
check(not left, f"sim v4.4: no leftover claims/slots/markers ({left})")
ok_o, iv_o, n_o, _ = sim("pilot")
non_o, ffs_o, early_o, _, _ = stats(iv_o)
print(f"info sim live v4.3: GPU 2 ran {non_o} non-FF + {ffs_o} FF units; FF started before the last non-FF start: {early_o}")
print("POOL_F44_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

"""Pool v4.12 (third GPU-5 FF slot for phase-S units) tests (CPU): tmp_f412/pool.py vs live v4.11.  Unit checks of the slot
rule and a GPU-5 simulation (w2, w3, w4) with phase-S sadi / iti / cast units (airline TRAIN tasks) and phase-E FF units (retail):
3 FF at once during phase S, never more than 2 FF while a phase-E FF unit runs, <= 1 CAST while sadi / iti are claimable, every
unit once, nothing left.  Prints POOL_F412_TESTS PASS."""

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


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = load("pool_v411", R / "pilot/pool.py")
new = load("pool_v412", R / "tmp_f412/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
check(new.FF_SLOTS == old.FF_SLOTS and new.FF_SLOTS_S_EXTRA == {"5": 1} and new.MAX_PROCS == old.MAX_PROCS, "FF_SLOTS / MAX_PROCS unchanged, extra 1 on GPU 5")
train = json.loads(new.F_MANIFEST.read_text())["splits"]["train_task_ids"]
S = [("airline", train[i], c) for i, c in enumerate(("f_sadi_s10", "f_iti_s10", "f_sadi_s20", "f_iti_s15"))]
E = [("retail", "1", "f_sadi_s10"), ("retail", "2", "f_iti_s10")]
with tempfile.TemporaryDirectory() as tmp:
    cl = Path(tmp)
    check(all(new.sadi_slot(u, cl, "5", True) for u in S[:3]) and len(list(cl.glob("ff_slot_gpu5_*"))) == 3, "phase S: 3 FF on GPU 5")
    check(new.sadi_slot(S[3], cl, "5", True) is False, "phase S: 4th FF refused")
    new.sadi_slot(S[2], cl, "5", False)
    check(new.sadi_slot(E[0], cl, "5", True) is False, "phase E: refused while 2 FF slots are held")
    new.sadi_slot(S[1], cl, "5", False)
    check(new.sadi_slot(E[0], cl, "5", True) is True and new.sadi_slot(E[1], cl, "5", True) is False, "phase E: 1 held -> one phase-E FF, then refused")
    check(new.sadi_slot(S[3], cl, "5", True) is True, "phase S may still take the 3rd slot next to a phase-E FF")
    for u in (S[0], S[3], E[0]):
        new.sadi_slot(u, cl, "5", False)
    check(not [p for p in cl.iterdir() if p.name.startswith(("ff_slot", "cap_"))] and not (cl / "ffx_mutex_gpuslot5").exists(), "all slots / mutexes released")
    c1, c2 = ("airline", train[5], "f_cast_s0.25"), ("airline", train[6], "f_cast_s0.25")
    check(new.sadi_slot(c1, cl, "5", True) is True and new.sadi_slot(c2, cl, "5", True) is False
          and new.sadi_slot(c2, cl, "5", True, cast_relax=True) is True, "CAST caps unchanged (strict 1, relaxed 2)")
    new.sadi_slot(c1, cl, "5", False)
    new.sadi_slot(c2, cl, "5", False)
    check(new.sadi_slot(S[0], cl, "2", True) is True and new.sadi_slot(S[1], cl, "2", True) is False, "GPU 2: still 1 exclusive FF slot")
    new.sadi_slot(S[0], cl, "2", False)


def sim():
    tmp = Path(tempfile.mkdtemp(prefix="sim_f412_"))
    for sub in ("claims", "logs", "f_dose"):
        (tmp / sub).mkdir()
    lines = [f"airline {t} {c}\n" for c in ("f_sadi_s5", "f_iti_s5", "f_cast_s0.25") for t in train[:6]]
    lines += [f"retail {i} {c}\n" for c in ("f_sadi_s5", "f_iti_s5") for i in range(6)]
    (tmp / "queue.txt").write_text("".join(lines))
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", SIM_POOL_DIR="tmp_f412", SIM_FF="/f_sadi_,/f_cast_,/f_iti_")
    procs = []
    for w in ("w2", "w3", "w4"):
        procs.append(subprocess.Popen([sys.executable, str(R / "probe/sim_pool_h3.py"), w, str(tmp)], env=dict(env, CUDA_VISIBLE_DEVICES="5"),
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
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
            iv.append({"a": float(a), "b": float(b), "dom": p[-3], "cond": p[-2]})
    left = [p.name for p in (tmp / "claims").iterdir() if p.is_dir() and p.name.startswith(("cap_", "ff_slot", "airline_", "retail_"))]
    shutil.rmtree(tmp, ignore_errors=True)
    return ok, iv, len(lines), left


def conc_at(rows, t):
    return sum(r["a"] <= t < r["b"] for r in rows)


ok, iv, n, left = sim()
check(ok and len(iv) == n and not left, f"sim: all {n} units once, nothing left ({len(iv)}, {left})")
check(max(conc_at(iv, r["a"] + 1e-6) for r in iv) == 3, "sim: 3 FF at once on GPU 5 during phase S")
e_runs = [r for r in iv if r["dom"] == "retail"]
check(all(conc_at(iv, r["a"] + 1e-6) <= 2 for r in e_runs), "sim: a phase-E FF unit only starts with <= 2 FF running (incl. itself)")
last_si = max(r["a"] for r in iv if r["dom"] == "airline" and r["cond"].startswith(("f_sadi", "f_iti")))
cast = [r for r in iv if r["cond"].startswith("f_cast")]
check(max(sum(c["a"] <= t < c["b"] for c in cast) for t in [r["a"] + 1e-6 for r in cast if r["a"] < last_si] or [0]) <= 1,
      "sim: <= 1 CAST at once while phase-S sadi / iti are claimable")
print("POOL_F412_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

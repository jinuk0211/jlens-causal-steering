"""Pool v4.10 (relaxed CAST cap) tests (CPU): tmp_f410/pool.py vs live v4.8 pilot/pool.py.
Unit checks of the cap logic, then two simulations on GPU 5 (w2, w3, w4): A only CAST units + non-FF -> 2 CAST at once;
B CAST + sadi units -> at most 1 CAST at once until the last sadi unit has started.  Prints POOL_F410_TESTS PASS."""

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


old = load("pool_v48", R / "pilot/pool.py")
new = load("pool_v410", R / "tmp_f410/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
check(new.MAX_PROCS == old.MAX_PROCS and new.FF_SLOTS == old.FF_SLOTS and new.METHOD_CAP == old.METHOD_CAP, "caps / slots unchanged")
c = [("airline", str(i), "f_cast_s0.25") for i in range(1, 5)]
s1 = ("airline", "9", "f_sadi_s5")
with tempfile.TemporaryDirectory() as tmp:
    cl = Path(tmp)
    check(new.sadi_slot(c[0], cl, "5", True) is True and (cl / "cap_cast_gpu5").is_dir(), "strict: first CAST takes the strict cap")
    check(new.sadi_slot(c[1], cl, "5", True) is False, "strict: second CAST refused")
    check(new.sadi_slot(c[1], cl, "5", True, cast_relax=True) is True and (cl / "cap_cast_gpu5_1").is_dir(), "relaxed: second CAST runs (2 slots)")
    check(new.sadi_slot(c[2], cl, "5", True, cast_relax=True) is False, "relaxed: third CAST refused (caps = slots = 2)")
    check(new.sadi_slot(s1, cl, "5", True) is False, "sadi refused while 2 CAST hold both FF slots")
    new.sadi_slot(c[0], cl, "5", False)
    check(not (cl / "cap_cast_gpu5").exists() and new.sadi_slot(c[2], cl, "5", True) is False,
          "strict claim refused while a relaxed CAST still holds a cap")
    check(new.sadi_slot(s1, cl, "5", True) is True, "sadi takes the freed slot")
    new.sadi_slot(s1, cl, "5", False)
    new.sadi_slot(c[1], cl, "5", False)
    check(not [p for p in cl.iterdir() if p.name.startswith(("cap_", "ff_slot"))], "all caps / slots released")
    (cl / "cap_cast_gpu5").mkdir()
    (cl / "cap_cast_gpu5" / "unit").write_text("airline_77_f_cast_s0.5")
    check(new.sadi_slot(c[0], cl, "5", True) is False and new.sadi_slot(c[0], cl, "5", True, cast_relax=True) is True
          and (cl / "cap_cast_gpu5_1").is_dir(), "pre-v4.10 strict cap held: strict refused, relaxed takes cap _1")
    new.sadi_slot(c[0], cl, "5", False)
    shutil.rmtree(cl / "cap_cast_gpu5")
    check(new.sadi_slot(c[0], cl, "2", True, cast_relax=True) is True and new.sadi_slot(c[1], cl, "2", True, cast_relax=True) is False,
          "GPU 2: one CAST (1 slot, exclusive)")
    new.sadi_slot(c[0], cl, "2", False)
    check(not (cl / "ffx_mutex_gpucap5").exists() and not (cl / "ffx_mutex_gpucap2").exists(), "cap mutexes released")


def sim(conds_per_task):
    tmp = Path(tempfile.mkdtemp(prefix="sim_f410_"))
    for sub in ("claims", "logs", "f_dose"):
        (tmp / sub).mkdir()
    tasks = [str(900 + i) for i in range(6)]
    (tmp / "queue.txt").write_text("".join(f"airline {t} {c}\n" for c in conds_per_task for t in tasks))
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", SIM_POOL_DIR="tmp_f410", SIM_FF="/f_sadi_,/f_cast_,/f_iti_")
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
            iv.append({"a": float(a), "b": float(b), "cond": s.split("/")[-2]})
    left = [p.name for p in (tmp / "claims").iterdir() if p.is_dir() and p.name.startswith(("cap_", "ff_slot", "airline_"))]
    shutil.rmtree(tmp, ignore_errors=True)
    return ok, iv, len(tasks) * len(conds_per_task), left


def max_conc(rows, until=None):
    pts = []
    for r in rows:
        a, b = r["a"], r["b"] if until is None else min(r["b"], until)
        if until is not None and a >= until:
            continue
        pts += [(a, 1), (b, -1)]
    best = cur = 0
    for _, d in sorted(pts, key=lambda p: (p[0], p[1])):
        cur += d
        best = max(best, cur)
    return best


ok, iv, n, left = sim(["f_cast_s0.25", "f_caa_s0.5"])
cast = [r for r in iv if r["cond"].startswith("f_cast")]
check(ok and len(iv) == n and not left, f"sim A: all {n} units once, nothing left ({len(iv)}, {left})")
check(max_conc(cast) == 2, f"sim A: no sadi/iti claimable -> 2 CAST at once on GPU 5 ({max_conc(cast)})")
ok, iv, n, left = sim(["f_sadi_s5", "f_cast_s0.25", "f_caa_s0.5"])
cast = [r for r in iv if r["cond"].startswith("f_cast")]
last_sadi = max(r["a"] for r in iv if r["cond"].startswith("f_sadi"))
check(ok and len(iv) == n and not left, f"sim B: all {n} units once, nothing left")
check(max_conc(cast, until=last_sadi) <= 1, f"sim B: <= 1 CAST at once while sadi units are still claimable ({max_conc(cast, until=last_sadi)})")
check(max_conc([r for r in iv if r["cond"].startswith(("f_cast", "f_sadi"))]) <= 2, "sim B: <= 2 FF units at once")
print("POOL_F410_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

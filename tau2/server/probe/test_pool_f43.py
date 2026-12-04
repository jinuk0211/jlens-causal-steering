"""Pool v4.3 (one f_cast unit per GPU) tests (CPU): tmp_f43/pool.py vs live v4.2.  Prints POOL_F43_TESTS PASS."""

import importlib.util
import sys
import tempfile
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = load("pool_v42", R / "pilot/pool.py")
new = load("pool_v43", R / "tmp_f43/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
with tempfile.TemporaryDirectory() as tmp:
    cl = Path(tmp)
    c1, c2, s1, i1 = ("airline", "4", "f_cast_s1"), ("airline", "5", "f_cast_s1"), ("airline", "6", "f_sadi_s5"), ("airline", "7", "f_iti_s5")
    check(new.sadi_slot(c1, cl, "5", True) is True and (cl / "cap_cast_gpu5").is_dir(), "GPU 5: first CAST takes cap + FF slot")
    check(new.sadi_slot(c2, cl, "5", True) is False and len(list(cl.glob("ff_slot_gpu5_*"))) == 1,
          "GPU 5: second CAST refused by the cap without holding an FF slot")
    check(new.sadi_slot(s1, cl, "5", True) is True and len(list(cl.glob("ff_slot_gpu5_*"))) == 2, "GPU 5: SADI gets the other FF slot")
    check(new.sadi_slot(i1, cl, "5", True) is False, "GPU 5: ITI waits (both FF slots held)")
    new.sadi_slot(s1, cl, "5", False)
    check(new.sadi_slot(c2, cl, "5", True) is False and new.sadi_slot(i1, cl, "5", True) is True,
          "GPU 5: after SADI ends, CAST still capped, ITI takes the slot")
    new.sadi_slot(c1, cl, "5", False)
    check(not (cl / "cap_cast_gpu5").exists() and len(list(cl.glob("ff_slot_gpu5_*"))) == 1, "CAST release frees cap + its slot")
    check(new.sadi_slot(c2, cl, "5", True) is True, "next CAST can start")
    new.sadi_slot(("airline", "99", "f_cast_s1"), cl, "5", False)
    check((cl / "cap_cast_gpu5").exists(), "release by a non-holder keeps the cap")
    new.sadi_slot(c2, cl, "5", False)
    new.sadi_slot(i1, cl, "5", False)
    check(not list(cl.iterdir()) or all(p.name == "ffx_gpu2" for p in cl.iterdir()), "all caps/slots released")
    check(new.sadi_slot(("airline", "8", "f_caa_s1"), cl, "5", True), "non-FF units unaffected")
    check(new.sadi_slot(c1, cl, "2", True) is True and new.sadi_slot(c2, cl, "2", True) is False, "GPU 2: one CAST (cap + exclusivity)")
    new.sadi_slot(c1, cl, "2", False)
    check(not (cl / "cap_cast_gpu2").exists() and not list((cl / "ffx_gpu2").iterdir()), "GPU 2 release clean")
print("POOL_F43_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

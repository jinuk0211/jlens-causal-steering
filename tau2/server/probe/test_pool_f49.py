"""Pool v4.9 tests (CPU): tmp_f49/pool.py vs live v4.8.  argv + intervention unchanged for every queued unit; strong-edge rungs
mapped to the Haiku user with the same argv shape as their grid rungs (only strength differs); registry tag.  Prints
POOL_F49_TESTS PASS."""

import importlib.util
import os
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


old = load("pool_v48", R / "pilot/pool.py")
new = load("pool_v49", R / "tmp_f49/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
check(all(new.USER_LLM.get(k) == v for k, v in old.USER_LLM.items()), "existing USER_LLM entries unchanged")
exp = {m: (2 * max(new.F_SPEC[m]["strengths"]), 4 * max(new.F_SPEC[m]["strengths"])) for m in new.F_ART if m != "mera"}
check(new.F_EDGE_STRONG == exp and "mera" not in new.F_EDGE_STRONG, f"F_EDGE_STRONG = 2x / 4x the strongest grid rung ({exp})")
for m, (s2, s4) in new.F_EDGE_STRONG.items():
    top = max(new.F_SPEC[m]["strengths"])
    for s in (s2, s4):
        c = new.f_name(m, s)
        a, b = new.tau2_argv("airline", "5", c), new.tau2_argv("airline", "5", new.f_name(m, top))
        ia, ib = new.intervention(c), new.intervention(new.f_name(m, top))
        same = {k: v for k, v in ia.items() if k != "strength"} == {k: v for k, v in ib.items() if k != "strength"}
        check(new.USER_LLM.get(c) == new.HAIKU_USER and len(a) == len(b) and same and float(ia.get("strength")) == float(s),
              f"{c}: Haiku user, same argv shape and intervention as {new.f_name(m, top)} except strength")
with tempfile.TemporaryDirectory() as tmp:
    ok, _ = new.proc_slot(Path(tmp), "5", "wt")
    check(ok and (Path(tmp) / "procs_gpu5" / "wt").read_text().split() == [str(os.getpid()), "caps=edge_strong"], "registry tag caps=edge_strong")
print("POOL_F49_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

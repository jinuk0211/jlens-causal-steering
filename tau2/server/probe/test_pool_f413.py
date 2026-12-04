"""Pool v4.13 tests (CPU): tmp_f413/pool.py vs live v4.12.  argv / intervention unchanged; phase-E FF on GPU 5 limited to 2
slots without the decision file or with "slots": 2, and to 3 with "slots": 3; phase S unchanged (3); GPU 2 unchanged.
Prints POOL_F413_TESTS PASS."""

import importlib.util
import json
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


old = load("pool_v412", R / "pilot/pool.py")
new = load("pool_v413", R / "tmp_f413/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
train = json.loads(new.F_MANIFEST.read_text())["splits"]["train_task_ids"]
E = [("retail", str(i), c) for i, c in enumerate(("f_sadi_s10", "f_iti_s10", "f_sadi_s10", "f_iti_s10"))]
S = [("airline", train[i], "f_sadi_s20") for i in range(4)]
with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as art:
    cl, art = Path(tmp), Path(art)
    new.ART = art

    def decide(slots):
        if slots is None:
            (art / "ff_phase_e_slots.json").unlink(missing_ok=True)
        else:
            (art / "ff_phase_e_slots.json").write_text(json.dumps({"slots": slots}))
        new._PE["t"] = 0.0

    def take_all(us, gpu="5"):
        got = [u for u in us if new.sadi_slot(u, cl, gpu, True)]
        for u in got:
            new.sadi_slot(u, cl, gpu, False)
        return len(got)

    for slots, exp in ((None, 2), (2, 2), (3, 3)):
        decide(slots)
        check(take_all(E) == exp, f"decision {slots}: phase-E FF on GPU 5 limited to {exp}")
    decide(None)
    check(take_all(S) == 3, "phase S: 3 FF on GPU 5 regardless of the decision")
    decide(3)
    check(take_all(E, "2") == 1, "GPU 2: 1 exclusive FF slot regardless")
    check(not [p for p in cl.iterdir() if p.name.startswith(("ff_slot", "cap_"))], "all slots released")
print("POOL_F413_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

"""Pool v4.14 tests (CPU): tmp_f414/pool.py vs live v4.13.  argv / intervention unchanged for every queued unit; f_j5: jlens_j5
intervention with the spec, Haiku user, no max_time, pinned (owner GPU), non-FF, phase S on TRAIN / phase E elsewhere, ready once
the spec exists; the backend accepts the intervention (InterventionConfig.from_dict).  Prints POOL_F414_TESTS PASS."""

import importlib.util
import json
import sys
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = load("pool_v413", R / "pilot/pool.py")
new = load("pool_v414", R / "tmp_f414/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
train = json.loads(new.F_MANIFEST.read_text())["splits"]["train_task_ids"]
iv = new.intervention("f_j5")
check(iv == {"kind": "steer", "method": "jlens_j5", "layer": 20, "strength": 0.0, "j5_spec_path": str(R / "artifacts/j5_spec.json")},
      f"f_j5 intervention {iv}")
argv = new.tau2_argv("airline", train[0], "f_j5")
agent = json.loads(argv[argv.index("--agent-llm-args") + 1])
check(argv[argv.index("--user-llm") + 1] == new.HAIKU_USER and "max_time" not in agent, "f_j5: Haiku user, no max_time")
check(new.pinned("f_j5") and new.affine("f_j5") and not new.is_ff(("airline", train[0], "f_j5")), "f_j5 pinned (owner GPU), non-FF")
check(new.phase_rank(("airline", train[0], "f_j5")) == 0 and new.phase_rank(("retail", "3", "f_j5")) == 1, "phase S on TRAIN, phase E elsewhere")
check(new.state(("airline", "999", "f_j5")) == ("ready" if (R / "artifacts/j5_spec.json").exists() else "blocked"), "state follows the spec file")
sys.path.insert(0, str(R / "tau2-bench/src"))
from tau2.agent.jlens_backend import InterventionConfig  # noqa: E402

cfg = InterventionConfig.from_dict(iv)
check(cfg.method == "jlens_j5" and cfg.j5_spec_path == R / "artifacts/j5_spec.json", "backend accepts the f_j5 intervention")
try:
    InterventionConfig.from_dict({"kind": "steer", "method": "jlens_vocab", "layer": 20, "strength": 0.0, "j5_spec_path": "x"})
    check(False, "j5_spec_path rejected for other methods")
except ValueError:
    check(True, "j5_spec_path rejected for other methods")
check(InterventionConfig.from_dict(old.intervention("f_caa_s0.5")).method == old.intervention("f_caa_s0.5")["method"],
      "existing interventions still validate")
print("POOL_F414_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

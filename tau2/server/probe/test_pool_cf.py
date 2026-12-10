"""Dry-run checks of the cf-patched pool copy (tmp_cf/poolcf) against the live pool: CPU only, no tau2 run."""

import importlib.util
import json
import sys
import tempfile
import threading
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


live = load(R / "pilot/pool.py", "pool_live")
new = load(R / "tmp_cf/poolcf/pool.py", "pool_cf")
ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok &= bool(cond)


def outcome(f, *args):
    try:
        return "ok", f(*args)
    except Exception as error:  # noqa: BLE001
        return "error", repr(error)


for c in ("detect", "fitx", "jlens", "caa", "sadi", "d7obs_s3", "d7c10_s3", "errguard_s3"):
    check(outcome(live.tau2_argv, "airline", "21", c) == outcome(new.tau2_argv, "airline", "21", c), f"argv unchanged for {c}")
    check(outcome(live.intervention, c) == outcome(new.intervention, c), f"intervention unchanged for {c}")
eg = new.intervention("errguard_s2")
cfe = new.intervention("cf_eg_s2")
cfo = new.intervention("cf_obs_s2")
check(cfe == eg, "cf_eg intervention == errguard")
check(cfo == {**{k: v for k, v in eg.items() if k not in ("rewrite_style", "rewrite_note")}, "rewrite_mode": "observe"},
      "cf_obs = errguard minus note, mode observe")
a_eg = new.tau2_argv("airline", "16", "errguard_s2")
ref = json.loads(a_eg[a_eg.index("--agent-llm-args") + 1])
ref.pop("max_time")
for c in ("cf_obs_s2", "cf_eg_s2"):
    argv = new.tau2_argv("airline", "16", c)
    args = json.loads(argv[argv.index("--agent-llm-args") + 1])
    check("max_time" not in args and args["max_new_tokens"] == 4096, f"{c}: no max_time, max_new_tokens 4096")
    drop = ("jlens_intervention", "jlens_telemetry_path")
    check({k: v for k, v in args.items() if k not in drop} == {k: v for k, v in ref.items() if k not in drop},
          f"{c}: other agent args as errguard")
    check(argv[argv.index("--seed") + 1] == "2" and json.loads(argv[argv.index("--user-llm-args") + 1]) == {"temperature": 0.7},
          f"{c}: seed 2, user T 0.7")
    check(argv[argv.index("--save-to") + 1] == f"pilot/airline/{c}/task_16", f"{c}: new output dir")
check(new.cf_partner(("airline", "8", "cf_obs_s5")) == ("airline", "8", "cf_eg_s5"), "partner obs -> eg")
check(new.cf_partner(("airline", "8", "cf_eg_s5")) == ("airline", "8", "cf_obs_s5"), "partner eg -> obs")
check(new.cf_partner(("airline", "8", "errguard_s5")) is None, "no partner for errguard")
check(new.state(("airline", "8", "cf_obs_s1")) == "ready", "state ready (no outputs yet)")

with tempfile.TemporaryDirectory() as tmp:
    claims = Path(tmp)
    notes = []
    u = ("airline", "8", "cf_obs_s1")
    res = {}
    th = threading.Thread(target=lambda: res.setdefault("r", new.wait_for_partner(u, claims, notes.append, poll=0.2)))
    t0 = time.time()
    th.start()
    time.sleep(1.5)
    check(th.is_alive(), "waits while the partner is unclaimed")
    (claims / "airline_8_cf_eg_s1").mkdir()
    th.join(5)
    check(not th.is_alive() and res.get("r") is True and 1.0 < time.time() - t0 < 4, "returns once the partner is claimed")
    check(new.wait_for_partner(("airline", "8", "errguard_s1"), claims, notes.append) is True, "non-cf unit does not wait")
    (claims / "airline_16_cf_obs_s1.failed").write_text("x")
    check(new.wait_for_partner(("airline", "16", "cf_eg_s1"), claims, notes.append, poll=0.1) is True,
          "failed partner does not block")
    check(new.wait_for_partner(("airline", "32", "cf_eg_s1"), claims, notes.append, poll=0.1, limit=0.5) is False, "times out")
    print(notes)
print("POOL_CF_TESTS", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

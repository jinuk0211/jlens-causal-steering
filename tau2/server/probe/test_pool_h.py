"""Dry-run checks of the Haiku-patched pool copy (tmp_h/poolh) against the live pool: CPU only, no tau2 run."""

import importlib.util
import json
import os
import sys
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


live = load(R / "pilot/pool.py", "pool_live")
new = load(R / "tmp_h/poolh/pool.py", "pool_h")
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


def arg(argv, flag):
    return argv[argv.index(flag) + 1]


for env in (None, "localhf/server:http://127.0.0.1:18090/qwen3.5-9b-x"):
    if env:
        os.environ["PILOT_USER_LLM"] = env
    for d, c in (("airline", "detect"), ("retail", "detect"), ("airline", "fitx"), ("airline", "jlens"), ("retail", "caa"),
                 ("airline", "sadi"), ("airline", "d7obs_s3"), ("airline", "d7c10_s3"), ("airline", "errguard_s3"),
                 ("airline", "cf_obs_s3"), ("airline", "cf_eg_s3")):
        check(outcome(live.tau2_argv, d, "21", c) == outcome(new.tau2_argv, d, "21", c), f"argv unchanged for {d} {c} (env {env})")
        check(outcome(live.intervention, c) == outcome(new.intervention, c), f"intervention unchanged for {c}")
    for d in ("airline", "retail"):
        h = new.tau2_argv(d, "7", "hdetect")
        ref = live.tau2_argv(d, "7", "detect")
        check(arg(h, "--user-llm") == "localhf/server:http://127.0.0.1:18091/claude-haiku", f"{d} hdetect: Haiku user (env {env})")
        ha, ra = json.loads(arg(h, "--agent-llm-args")), json.loads(arg(ref, "--agent-llm-args"))
        check("max_time" not in ha and ha["max_new_tokens"] == 4096, f"{d} hdetect: no max_time, max_new_tokens 4096")
        check(ha["jlens_intervention"] == ra["jlens_intervention"], f"{d} hdetect: same intervention as detect")
        check(ha["jlens_telemetry_path"] == ra["jlens_telemetry_path"].replace("/detect/", "/hdetect/"), f"{d} hdetect: own telemetry dir")
        drop = ("max_time", "jlens_telemetry_path")
        check({k: v for k, v in ha.items() if k not in drop} == {k: v for k, v in ra.items() if k not in drop},
              f"{d} hdetect: other agent args as detect")
        check(arg(h, "--save-to") == f"pilot/{d}/hdetect/task_7", f"{d} hdetect: new output dir")
        rest = lambda a: [x for i, x in enumerate(a) if i not in {a.index(f) + k for f in ("--user-llm", "--agent-llm-args", "--save-to") for k in (0, 1)}]
        check(rest(h) == rest(ref), f"{d} hdetect: every other flag as detect (seed {arg(h, '--seed')}, user args {arg(h, '--user-llm-args')}, trials {arg(h, '--num-trials')})")
os.environ.pop("PILOT_USER_LLM", None)
check(new.state(("airline", "21", "hdetect")) == "ready", "hdetect ready without any dependency")
check(new.state(("retail", "5", "hdetect")) == "ready", "retail hdetect ready")
check(not (R / "pilot/claims/airline_21_hdetect.skip").exists(), "no skip file written")
check(new.cf_partner(("airline", "8", "hdetect")) is None, "hdetect has no partner")
check(new.trials_of("hdetect") == 1, "1 trial")
saved = {k: os.environ.get(k) for k in ("CUDA_DEVICE_ORDER", "CUDA_VISIBLE_DEVICES")}
for order, vis, uuid, want in (("PCI_BUS_ID", "5", "GPU-e6c6cfdf-7256", True), ("PCI_BUS_ID", "2", "GPU-4c593ff4-fcc4", True),
                               ("PCI_BUS_ID", "2", "GPU-e6c6cfdf-7256", False), ("PCI_BUS_ID", "5", "GPU-4c593ff4-fcc4", False),
                               ("PCI_BUS_ID", "3", "GPU-4c593ff4-fcc4", False), ("FASTEST_FIRST", "5", "GPU-e6c6cfdf-7256", False),
                               ("PCI_BUS_ID", "", "GPU-e6c6cfdf-7256", False)):
    os.environ["CUDA_DEVICE_ORDER"], os.environ["CUDA_VISIBLE_DEVICES"] = order, vis
    check(new.gpu_ok(uuid) is want, f"gpu_ok({order}, {vis!r}, {uuid}) = {want}")
for k, v in saved.items():
    if v is None:
        os.environ.pop(k, None)
    else:
        os.environ[k] = v
notes = []
check(new.user_ready(("airline", "21", "detect"), notes.append) is True and not notes, "user_ready: 9B-user unit passes without a request")
check(new.user_ready(("retail", "5", "hdetect"), notes.append) is True, "user_ready: hdetect passes while the Haiku proxy is up")
real = new.USER_LLM["hdetect"]
new.USER_LLM["hdetect"] = "localhf/server:http://127.0.0.1:9/claude-haiku"
check(new.user_ready(("retail", "5", "hdetect"), notes.append) is False and notes, "user_ready: dead user server -> False, logged")
new.USER_LLM["hdetect"] = real
print(notes)
src = (R / "tmp_h/poolh/pool.py").read_text()
check(src.index("if not user_ready(unit, note):") < src.index("argv = tau2_argv(d, t, c)"), "main checks the user server before the run")
print("POOL_H_TESTS", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)

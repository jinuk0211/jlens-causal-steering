"""CPU simulation of the patched tmp_h3/pool.py main loop (per-task GPU affinity): stub torch (device UUID per
CUDA_VISIBLE_DEVICES) and stub tau2.cli.main (writes a finished results.json after a random 0.1-0.8 s), PILOT and the
outputs in a temp dir, sleeps capped at 0.1 s.  Usage: CUDA_VISIBLE_DEVICES=<5|2> python sim_pool_h3.py <worker> <tmpdir>."""

import json
import os
import random
import sys
import time
import types
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
name, tmp = sys.argv[1], Path(sys.argv[2])
UUID = {"5": "e6c6cfdf-7256-4b93-c0e4-461f39682ec2", "2": "4c593ff4-fcc4-39c9-d7b4-981dabee1cb3"}
torch = types.ModuleType("torch")
torch.cuda = types.SimpleNamespace(
    get_device_properties=lambda i: types.SimpleNamespace(uuid=UUID[os.environ["CUDA_VISIBLE_DEVICES"]]),
    reset_peak_memory_stats=lambda: None, max_memory_allocated=lambda: 0, memory_allocated=lambda: 0,
    memory_reserved=lambda: 0, empty_cache=lambda: open(tmp / "empty_cache.txt", "a").write("x\n"))
sys.modules["torch"] = torch
rng = random.Random(f"{name}-{os.getpid()}")


def fake_main():
    argv = sys.argv
    save = argv[argv.index("--save-to") + 1]
    t0 = time.time()
    try:
        _fake_run(save)
    finally:
        is_ff = any(pat in save for pat in os.environ.get("SIM_FF", "/h3_sadi/").split(","))
        with open(tmp / "intervals.txt", "a") as fh:
            fh.write(f"{os.environ['CUDA_VISIBLE_DEVICES']} {int(is_ff)} {t0:.4f} {time.time():.4f} {save}\n")


def _fake_run(save):
    if any(pat in save for pat in os.environ.get("SIM_FF", "/h3_sadi/").split(",")):
        running = tmp / "sadi_running"
        running.mkdir(exist_ok=True)
        mark = running / f"{os.environ['CUDA_VISIBLE_DEVICES']}_{os.getpid()}"
        mark.write_text(save)
        n = len(list(running.glob(f"{os.environ['CUDA_VISIBLE_DEVICES']}_*")))
        with open(tmp / "sadi_conc.txt", "a") as fh:
            fh.write(f"{os.environ['CUDA_VISIBLE_DEVICES']} {n}\n")
        time.sleep(rng.uniform(0.4, 1.0))
        mark.unlink()
    time.sleep(rng.uniform(0.1, 0.8))
    out = Path("data/simulations") / save / "results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"simulations": [{"id": "x", "reward_info": {"reward": 1.0}}]}))


tau2 = types.ModuleType("tau2")
cli = types.ModuleType("tau2.cli")
cli.main = fake_main
tau2.cli = cli
sys.modules["tau2"] = tau2
sys.modules["tau2.cli"] = cli
POOL_DIR = R / os.environ.get("SIM_POOL_DIR", "tmp_h3")
sys.path.insert(0, str(POOL_DIR))
import pool  # noqa: E402

assert Path(pool.__file__).resolve() == (POOL_DIR / "pool.py").resolve()
pool.PILOT = tmp
if hasattr(pool, "F_DOSE"):
    pool.F_DOSE = tmp / "f_dose"
pool._defer_nl_assertions = lambda: None
pool.user_ready = lambda u, note: True
pool.time = types.SimpleNamespace(sleep=lambda s: time.sleep(min(s, 0.1)), time=time.time, strftime=time.strftime,
                                  ctime=time.ctime)
os.chdir(tmp)
sys.argv = ["pool.py", "--worker", name]
raise SystemExit(pool.main())

"""H3-C pool v3 (per-GPU SADI slot) dry-run tests (CPU): tmp_h3s/pool.py vs the live v2 pilot/pool.py, plus multi-process
main-loop simulations with h3_sadi units (probe/sim_pool_h3.py): v3 must never run 2 SADI units on one GPU at once; the
same simulation on v2 is the control showing the detector sees overlap.  Run from tau2-bench/ with CUDA_VISIBLE_DEVICES= .
Prints POOL_H3S_TESTS PASS."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from collections import defaultdict
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = load("pool_v2", R / "pilot/pool.py")
new = load("pool_v3", R / "tmp_h3s/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


live_units = old.units()
check(sum(u[2].startswith("h3_") for u in live_units) == 500, f"live queue has the 500 main h3 units ({len(live_units)} units)")
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) for u in live_units), f"all {len(live_units)} live queue units: argv unchanged")
check(all(new.tau2_argv(d, t, "h3_sadi") == old.tau2_argv(d, t, "h3_sadi") for d, t in (("airline", "9"), ("retail", "5"))),
      "h3_sadi argv unchanged")
check(new.intervention("h3_sadi") == old.intervention("sadi") and new.intervention("h3_sadi")["implementation"] == "official",
      "h3_sadi = the official sadi intervention")

with tempfile.TemporaryDirectory() as tmp:
    cl = Path(tmp)
    s1, s2, m = ("airline", "1", "h3_sadi"), ("retail", "2", "h3_sadi"), ("airline", "1", "h3_jlens")
    check(new.sadi_slot(m, cl, "5", True) and not list(cl.iterdir()), "non-SADI unit: no slot used")
    check(new.sadi_slot(s1, cl, "5", True) is True, "first SADI unit takes the GPU 5 slot")
    check((cl / "sadi_slot_gpu5" / "unit").read_text() == "airline_1_h3_sadi", "slot records the unit")
    check(new.sadi_slot(s2, cl, "5", True) is False, "second SADI unit on GPU 5 refused")
    check(new.sadi_slot(s2, cl, "2", True) is True, "a SADI unit on GPU 2 has its own slot")
    new.sadi_slot(s2, cl, "5", False)
    check((cl / "sadi_slot_gpu5").exists(), "release by a non-holder is a no-op")
    new.sadi_slot(s1, cl, "5", False)
    check(not (cl / "sadi_slot_gpu5").exists(), "holder release frees the slot")
    check(new.sadi_slot(s2, cl, "5", True) is True, "slot reusable after release")
    res = []
    for p in cl.iterdir():
        import shutil
        shutil.rmtree(p)

    def grab(i):
        res.append(new.sadi_slot(("airline", str(i), "h3_sadi"), cl, "5", True))

    th = [threading.Thread(target=grab, args=(i,)) for i in range(10)]
    for x in th:
        x.start()
    for x in th:
        x.join()
    check(sum(res) == 1, f"10-thread race: exactly one slot holder ({sum(res)})")


def simulate(pool_dir, workers, tasks):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "claims").mkdir()
        (tmp / "logs").mkdir()
        main = ("h3_detect", "h3_jlens", "h3_caa", "h3_iti", "h3_austeer")
        lines = [f"{d} {t} {c}" for d, t in tasks for c in main] + [f"{d} {t} h3_sadi" for d, t in tasks]
        (tmp / "queue.txt").write_text("\n".join(lines) + "\n")
        env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", SIM_POOL_DIR=pool_dir)
        procs = []
        for w, g in workers:
            procs.append(subprocess.Popen([sys.executable, str(R / "probe/sim_pool_h3.py"), w, str(tmp)],
                                          env=dict(env, CUDA_VISIBLE_DEVICES=g), stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True))
            time.sleep(0.2)
        outs = [p.communicate(timeout=300)[0] for p in procs]
        runs = {f.stem: [json.loads(x) for x in f.open()] for f in (tmp / "h3_runs").glob("*.jsonl")}
        conc = defaultdict(int)
        for line in (tmp / "sadi_conc.txt").read_text().split("\n") if (tmp / "sadi_conc.txt").exists() else []:
            if line.strip():
                g, n = line.split()
                conc[g] = max(conc[g], int(n))
        owners = {f"{d}_{t}": json.loads((tmp / "claims" / f"gpu_{d}_{t}.json").read_text())["gpu"] for d, t in tasks}
        leftovers = [p.name for p in (tmp / "claims").iterdir() if p.is_dir()]
        return {"rc": [p.returncode for p in procs], "finished": all("queue finished" in o for o in outs),
                "runs": runs, "conc": dict(conc), "owners": owners, "leftovers": leftovers, "lines": lines,
                "out0": outs[0][-1500:]}


tasks = [("airline", str(900 + i)) if i % 2 == 0 else ("retail", str(900 + i)) for i in range(8)]
workers = [("w1", "5"), ("w2", "5"), ("w3", "5"), ("w4", "5"), ("w5", "2"), ("w6", "2")]
v3 = simulate("tmp_h3s", workers, tasks)
check(v3["rc"] == [0] * 6 and v3["finished"], f"v3 sim: all workers exit 0 with queue finished ({v3['rc']})")
if v3["rc"] != [0] * 6:
    print(v3["out0"])
names = [ln.replace(" ", "_") for ln in v3["lines"]]
check(sorted(v3["runs"]) == sorted(names), f"v3 sim: run metadata for all {len(names)} units incl. {len(tasks)} h3_sadi")
check(all([x["event"] for x in v3["runs"].get(n, [])] == ["start", "done"] for n in names), "v3 sim: each unit run exactly once")
same_gpu = all(len({x["gpu"] for c in ("h3_detect", "h3_jlens", "h3_caa", "h3_iti", "h3_austeer", "h3_sadi")
                    for x in v3["runs"].get(f"{d}_{t}_{c}", [])} | {v3["owners"][f"{d}_{t}"]}) == 1 for d, t in tasks)
check(same_gpu, f"v3 sim: every task's 6 units (incl. h3_sadi) on its owner GPU {v3['owners']}")
check(set(v3["owners"].values()) == {"5", "2"}, "v3 sim: both GPUs own tasks")
check(v3["conc"] and max(v3["conc"].values()) == 1, f"v3 sim: max concurrent SADI units per GPU = 1 ({v3['conc']})")
check(not v3["leftovers"], f"v3 sim: no leftover claims or slots ({v3['leftovers']})")
v2 = simulate("tmp_h3", workers, tasks)
print(f"info control: v2 pool (no slot) max concurrent SADI per GPU {v2['conc']}")
check(max(v2["conc"].values()) > 1, "control: the detector sees overlap without the slot (v2)")
single = simulate("tmp_h3s", workers[:5], tasks)
check(single["rc"] == [0] * 5 and single["finished"] and max(single["conc"].values()) == 1 and not single["leftovers"],
      f"v3 sim with the deployed layout (4 workers GPU 5, 1 worker GPU 2): ok, max SADI per GPU {single['conc']}")
print("POOL_H3S_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

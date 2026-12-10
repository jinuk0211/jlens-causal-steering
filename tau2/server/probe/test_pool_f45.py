"""Pool v4.5 (AMENDMENT affinity scope) tests (CPU): tmp_f45/pool.py vs live v4.4 pilot/pool.py.
Unit checks (pinned(), h3_order, h3_take least-owned, gpu_order, FF slot + CAST cap invariants) and two simulations:
  A backlog: 6 tasks all owned by GPU 2, w5 + w6 on GPU 2, w1 + w2 on GPU 5 -> every unit once, f_detect only on GPU 2,
    GPU 5 runs FF units of GPU-2 tasks, no GPU-2 FF overlap, <= 2 FF and <= 1 CAST at a time per GPU, owners unchanged;
  B ownership: 8 unowned tasks, w5 (GPU 2) + w1 (GPU 5) -> every task owned, owner counts differ by <= 1, f_detect on owner.
Run from tau2-bench/ with CUDA_VISIBLE_DEVICES= .  Prints POOL_F45_TESTS PASS."""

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
UUID = {"5": "e6c6cfdf-7256-4b93-c0e4-461f39682ec2", "2": "4c593ff4-fcc4-39c9-d7b4-981dabee1cb3"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = load("pool_v44", R / "pilot/pool.py")
new = load("pool_v45", R / "tmp_f45/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
check(new.FF_EXCLUSIVE == old.FF_EXCLUSIVE and new.FF_SLOTS == old.FF_SLOTS and new.METHOD_CAP == old.METHOD_CAP,
      "FF_EXCLUSIVE / FF_SLOTS / METHOD_CAP unchanged")
fq = [u for u in units if u[2].startswith("f_")]
check(all(new.pinned(u[2]) == (u[2] == "f_detect") for u in fq),
      f"queued F units: only f_detect pinned ({sum(new.pinned(u[2]) for u in fq)} pinned of {len(fq)})")
ext = ["f_cast_s0.5", "f_cast_s0.25", "f_mera_s0.7", "f_mera_s0.72", "f_caa_s0.25", "f_sadi_s2.5", "f_iti_s1.25", "f_austeer_s5"]
check(not any(new.pinned(c) for c in ext), "R3 extensions unpinned")
check(all(new.pinned(c) for c in ("f_detect", "h3_detect", "h3_jlens", "h3_sadi", "f_j5", "f_j5_s1", "f_jlens5_s2")),
      "f_detect, h3_*, and any non-baseline F condition (future J5) pinned")
mix = [("airline", "1", "f_sadi_s5"), ("airline", "1", "f_caa_s1"), ("airline", "2", "f_cast_s1"),
       ("airline", "2", "f_detect"), ("airline", "3", "f_iti_s5"), ("airline", "3", "f_mera_s0.331")]
check(new.gpu_order(mix, "5") == [mix[0], mix[2], mix[4], mix[1], mix[3], mix[5]], "GPU 5: FF first, stable")
check(new.gpu_order(mix, "2") == [mix[1], mix[3], mix[5], mix[0], mix[2], mix[4]], "GPU 2: non-FF first, stable")

with tempfile.TemporaryDirectory() as tmp:
    cl = Path(tmp)

    def own(t, g):
        (cl / f"gpu_airline_{t}.json").write_text(json.dumps({"gpu": g, "uuid": UUID[g], "worker": "x", "time": "x"}))

    own("1", "2")
    ready = [("airline", "1", "f_detect"), ("airline", "1", "f_sadi_s5"), ("airline", "1", "f_caa_s1"),
             ("airline", "9", "f_detect"), ("airline", "9", "f_iti_s5")]
    check(new.h3_order(ready, cl, "5") == [ready[1], ready[2], ready[4], ready[3]],
          "GPU 5 h3_order: GPU-2 task keeps its baselines, drops its f_detect; unowned f_detect last")
    check(new.h3_order(ready, cl, "2") == [ready[0], ready[1], ready[2], ready[4], ready[3]], "GPU 2 h3_order: owned f_detect kept")
    check(new.h3_take(("airline", "1", "f_sadi_s5"), cl, "5", UUID["5"], "w1") is True, "GPU 5 may run a GPU-2 task's baseline")
    check(new.h3_take(("airline", "1", "f_detect"), cl, "5", UUID["5"], "w1") is False, "GPU 5 refused a GPU-2 task's f_detect")
    check(new.h3_take(("airline", "7", "f_caa_s1"), cl, "5", UUID["5"], "w1") is True and not (cl / "gpu_airline_7.json").exists(),
          "baseline of an unowned task takes no ownership")
    own("2", "2")
    check(new.h3_take(("airline", "7", "f_detect"), cl, "2", UUID["2"], "w5") is False and not (cl / "gpu_airline_7.json").exists(),
          "least-owned: GPU 2 (2 tasks) may not take a new task while GPU 5 owns 0")
    check(new.h3_take(("airline", "7", "f_detect"), cl, "5", UUID["5"], "w1") is True, "least-owned: GPU 5 takes it")
    check(new.h3_take(("airline", "8", "f_detect"), cl, "5", UUID["5"], "w1") is True
          and new.h3_take(("airline", "6", "f_detect"), cl, "5", UUID["5"], "w1") is True
          and new.h3_take(("airline", "10", "f_detect"), cl, "5", UUID["5"], "w1") is False,
          "least-owned: GPU 5 may take at a tie (2:2 -> 3), not while ahead (3 vs 2)")
    check(new.h3_take(("airline", "10", "f_detect"), cl, "2", UUID["2"], "w5") is True, "least-owned: GPU 2 catches up")

with tempfile.TemporaryDirectory() as tmp:
    cl = Path(tmp)
    c1, c2, s1, i1 = ("airline", "4", "f_cast_s1"), ("airline", "5", "f_cast_s1"), ("airline", "6", "f_sadi_s5"), ("airline", "7", "f_iti_s5")
    check(new.sadi_slot(c1, cl, "5", True) is True and new.sadi_slot(c2, cl, "5", True) is False, "GPU 5: 1-CAST cap")
    check(new.sadi_slot(s1, cl, "5", True) is True and new.sadi_slot(i1, cl, "5", True) is False, "GPU 5: 2 FF slots")
    for u in (c1, s1):
        new.sadi_slot(u, cl, "5", False)
    check(new.sadi_slot(c1, cl, "2", True) is True and new.sadi_slot(("airline", "8", "f_caa_s1"), cl, "2", True) is False,
          "GPU 2: FF exclusive")
    new.sadi_slot(c1, cl, "2", False)
    check(all(p.name == "ffx_gpu2" for p in cl.iterdir()) and not list((cl / "ffx_gpu2").iterdir()), "slots/caps/markers released")


def sim(tasks, conds, workers, preown):
    tmp = Path(tempfile.mkdtemp(prefix="sim_f45_"))
    for sub in ("claims", "logs", "f_dose"):
        (tmp / sub).mkdir()
    for t, g in preown.items():
        (tmp / "claims" / f"gpu_airline_{t}.json").write_text(json.dumps({"gpu": g, "uuid": UUID[g], "worker": "pre", "time": "x"}))
    (tmp / "queue.txt").write_text("".join(f"airline {t} {c}\n" for t in tasks for c in conds))
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", SIM_POOL_DIR="tmp_f45", SIM_FF="/f_sadi_,/f_cast_,/f_iti_")
    procs = []
    for w, g in workers:
        procs.append(subprocess.Popen([sys.executable, str(R / "probe/sim_pool_h3.py"), w, str(tmp)],
                                      env=dict(env, CUDA_VISIBLE_DEVICES=g), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      text=True))
        time.sleep(0.2)
    outs = [p.communicate(timeout=1200)[0] for p in procs]
    ok = all(p.returncode == 0 for p in procs) and all("queue finished" in o for o in outs)
    if not ok:
        print(outs[0][-1500:])
    iv = []
    for ln in (tmp / "intervals.txt").read_text().splitlines():
        if ln.strip():
            g, ff, a, b, s = ln.split()
            iv.append({"gpu": g, "ff": int(ff), "a": float(a), "b": float(b), "cond": s.split("/")[-2],
                       "task": s.split("/")[-1].replace("task_", "")})
    owners = {p.name[len("gpu_airline_"):-5]: json.loads(p.read_text())["gpu"] for p in (tmp / "claims").glob("gpu_*.json")}
    left = [p.name for p in (tmp / "claims").iterdir() if p.is_dir() and p.name != "ffx_gpu2"]
    left += [p.name for p in (tmp / "claims" / "ffx_gpu2").iterdir()] if (tmp / "claims" / "ffx_gpu2").exists() else []
    shutil.rmtree(tmp, ignore_errors=True)
    return ok, iv, owners, left, tmp


def overlap(x, y):
    return x["a"] < y["b"] and y["a"] < x["b"]


def max_conc(rows):
    pts = sorted([(r["a"], 1) for r in rows] + [(r["b"], -1) for r in rows], key=lambda p: (p[0], p[1]))
    best = cur = 0
    for _, d in pts:
        cur += d
        best = max(best, cur)
    return best


conds = ["f_detect", "f_caa_s0.5", "f_cast_s1", "f_mera_s0.661", "f_sadi_s5", "f_iti_s5", "f_austeer_s10"]
tasks = [str(900 + i) for i in range(6)]
ok, iv, owners, left, tmpA = sim(tasks, conds, [("w5", "2"), ("w6", "2"), ("w1", "5"), ("w2", "5")], {t: "2" for t in tasks})
check(ok, "sim A: 4 workers exit 0 with queue finished")
check(sorted((r["task"], r["cond"]) for r in iv) == sorted((t, c) for t in tasks for c in conds),
      f"sim A: all {len(tasks) * len(conds)} units ran exactly once ({len(iv)})")
check(all(r["gpu"] == "2" for r in iv if r["cond"] == "f_detect"), "sim A: f_detect ran only on its owner GPU 2")
ff5 = [r for r in iv if r["ff"] and r["gpu"] == "5"]
ff2 = [r for r in iv if r["ff"] and r["gpu"] == "2"]
check(len(ff5) > 0, f"sim A: GPU 5 drained GPU-2-owned FF units ({len(ff5)} on GPU 5, {len(ff2)} on GPU 2)")
g2 = [r for r in iv if r["gpu"] == "2"]
bad = [(x["cond"], y["cond"]) for i, x in enumerate(g2) for y in g2[i + 1:] if (x["ff"] or y["ff"]) and overlap(x, y)]
check(not bad, f"sim A: no GPU-2 FF unit overlapped another GPU-2 unit ({bad[:3]})")
check(max_conc(ff5) <= 2, f"sim A: GPU 5 at most 2 FF units at once ({max_conc(ff5)})")
check(all(max_conc([r for r in iv if r["gpu"] == g and r["cond"].startswith("f_cast")]) <= 1 for g in ("2", "5")),
      "sim A: at most 1 CAST unit per GPU at once")
check(owners == {t: "2" for t in tasks}, "sim A: task owners unchanged (baselines take no ownership)")
check(not left, f"sim A: no leftover claims/slots/caps/markers ({left})")
print(f"info sim A: GPU 2 ran {sum(r['gpu'] == '2' for r in iv)} units ({len(ff2)} FF), GPU 5 ran "
      f"{sum(r['gpu'] == '5' for r in iv)} ({len(ff5)} FF)")

tasks = [str(800 + i) for i in range(8)]
ok, iv, owners, left, tmpB = sim(tasks, ["f_detect", "f_caa_s0.5", "f_sadi_s5"], [("w5", "2"), ("w1", "5")], {})
check(ok, "sim B: 2 workers exit 0 with queue finished")
n2 = sum(g == "2" for g in owners.values())
n5 = sum(g == "5" for g in owners.values())
check(len(owners) == 8 and abs(n2 - n5) <= 1, f"sim B: all 8 tasks owned, evenly (GPU 2 {n2}, GPU 5 {n5})")
check(all(r["gpu"] == owners[r["task"]] for r in iv if r["cond"] == "f_detect"), "sim B: f_detect ran on its owner GPU")
check(not left, f"sim B: no leftover claims ({left})")
print("POOL_F45_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

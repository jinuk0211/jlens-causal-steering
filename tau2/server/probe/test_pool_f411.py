"""Pool v4.11 (GPU-2 phase-E order by projected makespan + phase-E arm order) tests (CPU): tmp_f411/pool.py vs live v4.10.
Unit checks of gpu2_ff_now / remaining_hours / order_phase_e / gpu2_phase_e and a 5-worker simulation (w2-w4 GPU 5, w5-w6 GPU 2)
on an FF-heavy phase-E queue: every unit once, GPU 2 starts FF while non-FF phase-E units remain, no GPU-2 FF overlap, <= 2 FF
on GPU 5, CAST starts only after every sadi / iti unit has started (arm order), nothing left.  Prints POOL_F411_TESTS PASS."""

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


old = load("pool_v410", R / "pilot/pool.py")
new = load("pool_v411", R / "tmp_f411/pool.py")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) and new.intervention(u[2]) == old.intervention(u[2]) for u in units),
      f"all {len(units)} queued units: argv + intervention unchanged")
check(new.gpu2_ff_now(74, 51) is False, "74 FF h / 51 non-FF h: keep GPU 2 on non-FF (max(37, 17) < max(25, 51))")
check(new.gpu2_ff_now(60, 10) is True, "60 FF h / 10 non-FF h: GPU 2 takes FF (max(20, 10) < max(30, 3.3))")
check(new.gpu2_ff_now(0, 5) is False and new.gpu2_ff_now(5, 0) is True, "edge cases: no FF -> non-FF; no non-FF -> FF")
train = json.loads(new.F_MANIFEST.read_text())["splits"]["train_task_ids"]
mix = [("retail", "1", "f_cast_s0.25"), ("retail", "1", "f_mera_s0.661"), ("retail", "2", "f_sadi_s10"), ("airline", train[0], "f_cast_s0.25"),
       ("retail", "2", "f_detect"), ("retail", "3", "f_iti_s5"), ("retail", "3", "f_caa_s0.5"), ("airline", train[1], "f_caa_s1")]
for g in ("5", "2"):
    base = sorted(new.gpu_order(mix, g), key=new.phase_rank)
    got = new.order_phase_e(base, g)
    s_part = [u for u in base if not new.phase_rank(u)]
    ff = [mix[2], mix[5], mix[0]]
    non = [mix[4], mix[6], mix[1]]
    check(got == s_part + (ff + non if g == "5" else non + ff),
          f"GPU {g}: phase S first, then phase-E arms in order (FF: sadi, iti, cast; non-FF: detect, caa, mera)")
todo = [("retail", str(i), "f_sadi_s5") for i in range(10)] + [("retail", str(i), "f_caa_s0.5") for i in range(2)]
states = {u: "ready" for u in todo}
new._MEAN.update(t=time.time(), m={"f_sadi_s5": 60.0, "f_caa_s0.5": 10.0})
ffh, nonh = new.remaining_hours(todo, states)
check(abs(ffh - 10) < 1e-9 and abs(nonh - 1 / 3) < 1e-9, f"remaining_hours from per-condition means ({ffh:.2f}, {nonh:.2f})")
r, mode, _, _ = new.gpu2_phase_e(new.order_phase_e(todo, "2"), todo, states)
check(mode is True and r == todo[:10], "FF-heavy backlog: GPU 2 in FF mode, phase-E non-FF left out")
todo2 = [("retail", str(i), "f_sadi_s5") for i in range(2)] + [("retail", str(i), "f_caa_s0.5") for i in range(40)]
st2 = {u: "ready" for u in todo2}
r, mode, _, _ = new.gpu2_phase_e(new.order_phase_e(todo2, "2"), todo2, st2)
check(mode is False and r == new.order_phase_e(todo2, "2"), "non-FF-heavy backlog: GPU 2 keeps non-FF first")
st2[todo2[0]] = "done"
check(abs(new.remaining_hours(todo2, st2)[0] - 1.0) < 1e-9, "done units do not count")


def sim(pool_dir):
    tmp = Path(tempfile.mkdtemp(prefix="sim_f411_"))
    for sub in ("claims", "logs", "f_dose"):
        (tmp / sub).mkdir()
    tasks = [("retail", str(i)) for i in range(8)]
    conds = ["f_caa_s0.5", "f_sadi_s5", "f_iti_s5", "f_cast_s0.25"]
    (tmp / "queue.txt").write_text("".join(f"{d} {t} {c}\n" for c in conds for d, t in tasks))
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", SIM_POOL_DIR=pool_dir, SIM_FF="/f_sadi_,/f_cast_,/f_iti_")
    procs = []
    t0 = time.time()
    for w, g in (("w2", "5"), ("w3", "5"), ("w4", "5"), ("w5", "2"), ("w6", "2")):
        procs.append(subprocess.Popen([sys.executable, str(R / "probe/sim_pool_h3.py"), w, str(tmp)], env=dict(env, CUDA_VISIBLE_DEVICES=g),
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
            iv.append({"gpu": g, "ff": int(ff), "a": float(a), "b": float(b), "cond": s.split("/")[-2]})
    left = [p.name for p in (tmp / "claims").iterdir() if p.is_dir() and p.name.startswith(("cap_", "ff_slot", "retail_"))]
    shutil.rmtree(tmp, ignore_errors=True)
    return ok, iv, len(tasks) * len(conds), left, max(r["b"] for r in iv) - t0 if iv else None


def max_conc(rows):
    pts = sorted([(r["a"], 1) for r in rows] + [(r["b"], -1) for r in rows], key=lambda p: (p[0], p[1]))
    best = cur = 0
    for _, d in pts:
        cur += d
        best = max(best, cur)
    return best


ok, iv, n, left, span = sim("tmp_f411")
check(ok and len(iv) == n and not left, f"sim: all {n} units once, nothing left ({len(iv)}, {left})")
g2 = [r for r in iv if r["gpu"] == "2"]
last_non = max(r["a"] for r in iv if not r["ff"])
check(any(r["ff"] and r["a"] < last_non for r in g2), "sim: GPU 2 started FF while phase-E non-FF units remained (makespan mode)")
bad = [(x["cond"], y["cond"]) for i, x in enumerate(g2) for y in g2[i + 1:] if (x["ff"] or y["ff"]) and x["a"] < y["b"] and y["a"] < x["b"]]
check(not bad, f"sim: no GPU-2 FF overlap ({bad[:3]})")
check(max_conc([r for r in iv if r["gpu"] == "5" and r["ff"]]) <= 2, "sim: <= 2 FF at once on GPU 5")
first_cast = min(r["a"] for r in iv if r["cond"].startswith("f_cast"))
check(first_cast >= max(r["a"] for r in iv if r["cond"].startswith(("f_sadi", "f_iti"))) - 0.05,
      "sim: CAST phase-E units start only after every sadi / iti unit started (arm order)")
ok_o, iv_o, n_o, _, span_o = sim("pilot")
print(f"info makespan: v4.11 {span:.1f} s vs live v4.10 {span_o:.1f} s (random unit times; FF units ~2.5x non-FF)")
print("POOL_F411_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

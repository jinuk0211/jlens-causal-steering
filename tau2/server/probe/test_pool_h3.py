"""H3-C dry-run tests (CPU): patched tmp_h3/pool.py (v2, per-task GPU affinity) vs live pilot/pool.py, plus a 6-process
simulation of the main loop (probe/sim_pool_h3.py).  Run from tau2-bench/ with CUDA_VISIBLE_DEVICES= .
Prints POOL_H3_TESTS PASS."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = load("pool_old", R / "pilot/pool.py")
new = load("pool_new", R / "tmp_h3/pool.py")
BASES = ("detect", "jlens", "caa", "sadi", "iti", "austeer")
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def argmap(argv):
    out = {argv[i]: argv[i + 1] for i in range(2, len(argv) - 1, 2) if argv[i].startswith("--")}
    out["--agent-llm-args"] = json.loads(out["--agent-llm-args"])
    out["--user-llm-args"] = json.loads(out["--user-llm-args"])
    return out


check(new.H3 == tuple(f"h3_{b}" for b in BASES), "H3 condition names")
for b in BASES:
    c = f"h3_{b}"
    check(new.intervention(c) == new.intervention(b) == old.intervention(b), f"{c}: intervention == {b} (old and new)")
    for d, t in (("airline", "9"), ("retail", "10")):
        a = argmap(new.tau2_argv(d, t, c))
        ref = argmap(old.tau2_argv(d, t, "hdetect" if b == "detect" else b))
        ag, rg = a["--agent-llm-args"], dict(ref["--agent-llm-args"])
        rg.pop("max_time", None)
        check("max_time" not in ag, f"{c} {d}: no max_time")
        check(ag["jlens_telemetry_path"] == f"data/jlens-telemetry/pilot/{d}/{c}/{{task_id}}-{{simulation_id}}.jsonl",
              f"{c} {d}: telemetry path {ag['jlens_telemetry_path']}")
        ag2 = {k: v for k, v in ag.items() if k != "jlens_telemetry_path"}
        rg.pop("jlens_telemetry_path")
        check(ag2 == rg, f"{c} {d}: agent args == {'hdetect' if b == 'detect' else b} (minus max_time / telemetry path)")
        check(a["--user-llm"] == new.HAIKU_USER, f"{c} {d}: Haiku user {a['--user-llm']}")
        check(a["--user-llm-args"] == {}, f"{c} {d}: user args {{}}")
        check(a["--seed"] == "300" and a["--num-trials"] == "1" and a["--max-steps"] == "200",
              f"{c} {d}: seed 300, 1 trial, max-steps 200")
        check(a["--save-to"] == f"pilot/{d}/{c}/task_{t}", f"{c} {d}: save-to {a['--save-to']}")
        others = {k: v for k, v in a.items() if k not in ("--agent-llm-args", "--save-to")}
        others_ref = {k: v for k, v in ref.items() if k not in ("--agent-llm-args", "--save-to", "--user-llm")}
        others.pop("--user-llm")
        check(others == others_ref, f"{c} {d}: remaining argv == reference")
    if b == "detect":
        check(new.intervention(c) == old.intervention("hdetect"), "h3_detect intervention == hdetect")

conds = sorted({u[2] for u in old.units()} | {"detect", "fitx", "hdetect", "jlens", "caa", "sadi", "iti", "austeer"})
same = all(new.tau2_argv(d, t, c) == old.tau2_argv(d, t, c) for d, t, c in old.units())
check(same, f"all {len(old.units())} existing queue units: argv unchanged")
same = all(new.tau2_argv("airline", "9", c) == old.tau2_argv("airline", "9", c) for c in conds)
check(same, f"{len(conds)} existing conditions: argv unchanged")

for name in ("FIT_DONE", "caa-vocab.pt", "caa-vocab.dose.json", "sadi-official.pt", "iti-official.pt", "austeer-official.pt"):
    check((R / "artifacts" / name).exists(), f"artifact {name}")
from tau2.agent.jlens_backend import InterventionConfig  # noqa: E402

for b in BASES:
    cfg = InterventionConfig.from_dict(new.intervention(f"h3_{b}"))
    check(cfg.trigger_spec_path is not None and str(cfg.trigger_spec_path) == str(new.TRIGGER),
          f"h3_{b}: InterventionConfig ok ({cfg.method}, layer {cfg.layer}, strength {cfg.strength}), same trigger")

U5, U2 = "e6c6cfdf-7256-4b93-c0e4-461f39682ec2", "4c593ff4-fcc4-39c9-d7b4-981dabee1cb3"
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "claims").mkdir()
    lines = [f"airline 9999 h3_{b}" for b in BASES] + [f"retail 9998 h3_{b}" for b in BASES] + ["airline 9999 jlens"]
    (tmp / "queue.txt").write_text("# test\n" + "\n".join(lines) + "\n")
    new.PILOT = tmp
    tu = new.units()
    check(len(tu) == 13, "temp queue parsed")
    st = {u: new.state(u) for u in tu}
    check(all(st[u] == "ready" for u in tu if u[2].startswith("h3_")), f"h3 units ready without detect: {set(st.values())}")
    check(st[("airline", "9999", "jlens")] == "blocked", "plain jlens still blocked on detect")
    check(not list((tmp / "claims").glob("*.skip")), "no skip marker written for h3 units")
    art = new.ART
    with tempfile.TemporaryDirectory() as empty:
        new.ART = Path(empty)
        check(new.state(("airline", "9999", "h3_jlens")) == "blocked", "h3 blocked without FIT_DONE")
    new.ART = art
    cl = tmp / "claims"
    a = ("airline", "9999", "h3_jlens")
    r = ("retail", "9998", "h3_iti")
    check(new.h3_take(("airline", "9999", "jlens"), cl, "5", U5, "w1") is True and not list(cl.glob("gpu_*")),
          "non-h3 unit: take is a no-op")
    check(new.h3_take(a, cl, "5", U5, "w1") is True, "first take: GPU 5 owns airline 9999")
    own = new.h3_owner("airline", "9999", cl)
    check(own["gpu"] == "5" and own["uuid"] == U5 and own["worker"] == "w1", f"owner file {own}")
    check(new.h3_take(("airline", "9999", "h3_caa"), cl, "5", U5, "w2") is True, "same GPU, other worker: allowed")
    check(new.h3_take(("airline", "9999", "h3_iti"), cl, "2", U2, "w5") is False, "other GPU: refused")
    check(new.h3_owner("airline", "9999", cl)["gpu"] == "5", "owner unchanged after the refused take")
    check(not list(cl.glob(".gpu_*")), "no temp owner files left")
    ready = [u for u in tu if u[2].startswith("h3_")] + [("airline", "9999", "jlens")]
    o5 = new.h3_order(ready, cl, "5")
    o2 = new.h3_order(ready, cl, "2")
    check([u[:2] for u in o5[:6]] == [("airline", "9999")] * 6 and len(o5) == 13, "GPU 5: own task first, then the rest")
    check(all(u[:2] != ("airline", "9999") or u[2] == "jlens" for u in o2) and len(o2) == 7,
          "GPU 2: another GPU's h3 units dropped, unowned + non-h3 kept")
    check(new.h3_take(r, cl, "2", U2, "w5") is True
          and all(u[0] == "airline" for u in new.h3_order(ready, cl, "5")),
          "after GPU 2 takes retail 9998, GPU 5 sees only airline units")
    for p in cl.glob("gpu_*"):
        p.unlink()
    results = {}

    def race(i, gpu, uuid):
        results[i] = (gpu, new.h3_take(("retail", "9998", "h3_caa"), cl, gpu, uuid, f"r{i}"))

    threads = [threading.Thread(target=race, args=(i, *(("5", U5) if i % 2 else ("2", U2)))) for i in range(12)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    winner = new.h3_owner("retail", "9998", cl)["gpu"]
    check(all(ok == (g == winner) for g, ok in results.values()),
          f"12-thread race: one owner (GPU {winner}), every take consistent")
    new.h3_record(a, "5", U5, "w1", event="start")
    new.h3_record(a, "5", U5, "w1", event="done", minutes=1.0)
    new.h3_record(("airline", "9999", "jlens"), "5", U5, "w1", event="start")
    recs = [json.loads(x) for x in (tmp / "h3_runs" / "airline_9999_h3_jlens.jsonl").open()]
    check([x["event"] for x in recs] == ["start", "done"] and recs[0]["uuid"] == U5 and recs[0]["gpu"] == "5",
          "h3_record: per-unit metadata with GPU index + UUID")
    check(not (tmp / "h3_runs" / "airline_9999_jlens.jsonl").exists(), "h3_record: non-h3 unit not recorded")

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "claims").mkdir()
    (tmp / "logs").mkdir()
    tasks = [("airline", "901"), ("retail", "902"), ("airline", "903"), ("retail", "904"), ("airline", "905")]
    sconds = ("h3_detect", "h3_jlens", "h3_caa", "h3_iti", "h3_austeer")
    (tmp / "queue.txt").write_text("".join(f"{d} {t} {c}\n" for d, t in tasks for c in sconds))
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID")
    procs = []
    for w, g in (("w1", "5"), ("w2", "5"), ("w3", "5"), ("w4", "5"), ("w5", "2"), ("w6", "2")):
        procs.append(subprocess.Popen([sys.executable, str(R / "probe/sim_pool_h3.py"), w, str(tmp)],
                                      env=dict(env, CUDA_VISIBLE_DEVICES=g), stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True))
        time.sleep(0.3)
    outs = [p.communicate(timeout=180)[0] for p in procs]
    check(all(p.returncode == 0 for p in procs), f"sim: all 6 workers exit 0 ({[p.returncode for p in procs]})")
    if not all(p.returncode == 0 for p in procs):
        print(outs[0][-2000:])
    check(all("queue finished" in o for o in outs), "sim: every worker logs queue finished")
    runs = {f.stem: [json.loads(x) for x in f.open()] for f in (tmp / "h3_runs").glob("*.jsonl")} if (tmp / "h3_runs").exists() else {}
    names = [f"{d}_{t}_{c}" for d, t in tasks for c in sconds]
    check(sorted(runs) == sorted(names), f"sim: run metadata for all {len(names)} units")
    check(all([x["event"] for x in runs.get(n, [])] == ["start", "done"] for n in names),
          "sim: each unit started and done exactly once")
    per_task = {}
    for d, t in tasks:
        gpus = {(x["gpu"], x["uuid"]) for c in sconds for x in runs.get(f"{d}_{t}_{c}", [])}
        own = new.h3_owner(d, t, tmp / "claims") or {}
        per_task[f"{d[0]}{t}"] = own.get("gpu")
        check(len(gpus) == 1 and gpus == {(own.get("gpu"), own.get("uuid"))},
              f"sim: {d} {t}: all 5 units on owner GPU {own.get('gpu')}")
    check(set(per_task.values()) == {"5", "2"}, f"sim: both GPUs used {per_task}")
    workers = {x["worker"] for n in names for x in runs.get(n, [])}
    check(len(workers) >= 5, f"sim: {len(workers)} workers did units")
    check(not list((tmp / "claims").glob("*.failed")) and not [p for p in (tmp / "claims").iterdir() if p.is_dir()],
          "sim: no failed units, no leftover claims")

q = subprocess.run([sys.executable, str(R / "probe/build_h3_queue.py"), str(R / "pilot/queue.txt"), "main"],
                   capture_output=True, text=True)
check(q.returncode == 0, f"queue build rc {q.returncode} {q.stderr[-300:]}")
qtext = q.stdout
base = (R / "pilot/queue.txt").read_text()
check(qtext.startswith(base), "new queue keeps the old queue as its prefix")
h3 = [ln.split() for ln in qtext.splitlines() if ln.strip() and not ln.startswith("#") and ln.split()[2].startswith("h3_")]
check(len(h3) == 500, f"500 h3 units ({len(h3)})")
groups = {}
for d, t, c in h3:
    groups.setdefault((d, t), []).append(c)
check(len(groups) == 100 and all(v == ["h3_detect", "h3_jlens", "h3_caa", "h3_iti", "h3_austeer"] for v in groups.values()),
      "100 tasks x 5 conditions (no SADI) in order, adjacent")
hd = {(d, t) for d, t, c in (ln.split() for ln in base.splitlines() if ln.strip() and not ln.startswith("#")) if c == "hdetect"}
check(set(groups) == hd, "h3 task set == hdetect task set")
check(sum(d == "airline" for d, _ in groups) == 50, "airline 50 + retail 50")
with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
    fh.write(qtext)
s = subprocess.run([sys.executable, str(R / "probe/build_h3_queue.py"), fh.name, "sadi"], capture_output=True, text=True)
sl = [ln.split() for ln in s.stdout.splitlines() if ln.strip() and not ln.startswith("#") and ln.split()[2] == "h3_sadi"]
check(s.returncode == 0 and s.stdout.startswith(qtext) and len(sl) == 100 and {(d, t) for d, t, _ in sl} == hd,
      "sadi mode: 100 h3_sadi units appended after the main block")
s2 = subprocess.run([sys.executable, str(R / "probe/build_h3_queue.py"), str(R / "pilot/queue.txt"), "sadi"],
                    capture_output=True, text=True)
check(s2.returncode != 0, "sadi mode refuses a queue without the main h3 block")
os.unlink(fh.name)
print("POOL_H3_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

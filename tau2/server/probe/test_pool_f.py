"""F-run dry-run tests (CPU): tmp_f/pool.py (v4) vs the live v3 pilot/pool.py, the phase S queue builder, the selection rule,
and a 5-worker main-loop simulation (probe/sim_pool_h3.py) with full-forward slots.  Run from tau2-bench/ with
CUDA_VISIBLE_DEVICES= .  Prints POOL_F_TESTS PASS."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
MANIFEST = R / "jlens-causal-steering/configs/taubench_airline_official_baselines_qwen35_4b.json"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = load("pool_v3", R / "pilot/pool.py")
new = load("pool_v4", R / "tmp_f/pool.py")
bq = load("build_f_queue", R / "probe/build_f_queue.py")
fs = load("f_select", R / "probe/f_select.py")
man = json.loads(MANIFEST.read_text())
spec = man["failure_modes"]["tool_call_error"]["methods"]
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


expected = ["f_detect"] + [f"f_{m}_s{float(s):g}" for m in ("caa", "cast", "mera", "sadi", "iti", "austeer") for s in spec[m]["strengths"]]
check(list(new.F_CONDS) == expected == bq.f_conds(), f"F_CONDS = manifest grid ({len(expected)}): {expected}")
check(expected[1:] == ["f_caa_s0.5", "f_caa_s1", "f_caa_s2", "f_cast_s1", "f_cast_s1.5", "f_cast_s3", "f_mera_s0.001",
                       "f_mera_s0.331", "f_mera_s0.661", "f_sadi_s5", "f_sadi_s10", "f_sadi_s20", "f_iti_s5", "f_iti_s10",
                       "f_iti_s15", "f_austeer_s10", "f_austeer_s20", "f_austeer_s50"], "grid = h-04 spec")
check(new.intervention("f_detect") == old.intervention("detect") == old.intervention("hdetect"), "f_detect = detect")
from tau2.agent.jlens_backend import InterventionConfig  # noqa: E402

for c in expected[1:]:
    m, s = new.f_split(c)
    iv = new.intervention(c)
    ref = spec[m]["intervention"]
    ok = (iv["method"] == m and iv["implementation"] == "official" and iv["layer"] == ref["layer"] and iv["kind"] == "steer"
          and iv.get("official_options") == ref.get("official_options") and iv["strength"] == s
          and "trigger_spec_path" not in iv and "boundaries" not in iv and "turn_indices" not in iv
          and iv["vector_path"] == str(R / "artifacts" / new.F_ART[m]))
    cfg = InterventionConfig.from_dict(iv)
    check(ok and cfg.trigger_spec_path is None and not cfg.boundaries and not cfg.turn_indices,
          f"{c}: {m} layer {iv['layer']} strength {s} options {iv.get('official_options')} always on, artifact {new.F_ART[m]}")
    check(Path(iv["vector_path"]).is_file(), f"{c}: artifact exists")
for c in expected:
    for d, t in (("airline", "9"), ("retail", "5")):
        a = argmap(new.tau2_argv(d, t, c))
        ref = argmap(old.tau2_argv(d, t, "hdetect"))
        ag, rg = dict(a["--agent-llm-args"]), dict(ref["--agent-llm-args"])
        same_rest = ({k: v for k, v in ag.items() if k not in ("jlens_intervention", "jlens_telemetry_path")}
                     == {k: v for k, v in rg.items() if k not in ("jlens_intervention", "jlens_telemetry_path")})
        ok = (a["--user-llm"] == new.HAIKU_USER and a["--user-llm-args"] == {} and "max_time" not in ag and a["--seed"] == "300"
              and a["--num-trials"] == "1" and a["--save-to"] == f"pilot/{d}/{c}/task_{t}"
              and ag["jlens_telemetry_path"] == f"data/jlens-telemetry/pilot/{d}/{c}/{{task_id}}-{{simulation_id}}.jsonl"
              and ag["jlens_intervention"] == new.intervention(c) and same_rest
              and {k: v for k, v in a.items() if k not in ("--agent-llm-args", "--save-to")}
              == {k: v for k, v in ref.items() if k not in ("--agent-llm-args", "--save-to")})
        if not ok:
            check(False, f"{c} {d}: argv")
check(True, f"argv of all {len(expected)} F conditions x 2 domains: Haiku user, no max_time, seed 300, own save_to/telemetry, "
            "rest == hdetect")
live_units = old.units()
check(all(new.tau2_argv(*u) == old.tau2_argv(*u) for u in live_units), f"all {len(live_units)} live queue units: argv unchanged")
check(all(new.intervention(c) == old.intervention(c) for c in ("detect", "jlens", "caa", "sadi", "iti", "austeer", "h3_jlens")),
      "existing interventions unchanged")

U5, U2 = "e6c6cfdf-7256-4b93-c0e4-461f39682ec2", "4c593ff4-fcc4-39c9-d7b4-981dabee1cb3"
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    cl = tmp / "claims"
    cl.mkdir()
    (tmp / "queue.txt").write_text("".join(f"airline 9999 {c}\n" for c in expected))
    new.PILOT = tmp
    new.F_DOSE = tmp / "f_dose"
    new.F_DOSE.mkdir()
    lad = {m: new.f_ladder(m) for m in new.F_ART}
    check(lad["mera"] == [0.661, 0.331, 0.001] and lad["cast"] == [1.0, 1.5, 3.0] and lad["caa"] == [0.5, 1.0, 2.0],
          f"dose ladders ascending dose (MERA alpha descending): {lad}")
    low = {new.f_name(m, v[0]) for m, v in lad.items()}
    st = {u[2]: new.state(u) for u in new.units()}
    check(all(st[c] == "ready" for c in low | {"f_detect"}) and all(st[c] == "blocked" for c in expected if c not in low | {"f_detect"}),
          "R1: lowest-dose rung + f_detect ready, higher rungs blocked until opened")
    for m, v in lad.items():
        for s in v[1:]:
            (new.F_DOSE / f"{m}_s{s:g}.open").write_text("x")
    check(all(new.state(u) == "ready" for u in new.units()), "opened rungs ready (artifacts present)")
    (new.F_DOSE / "cast_s3.skip").write_text("not run, degenerate at lower dose")
    check(new.state(("airline", "9999", "f_cast_s3")) == "skip" and (cl / "airline_9999_f_cast_s3.skip").exists(),
          "R2: .skip gate -> unit skipped with the reason as claim marker")
    (cl / "airline_9999_f_cast_s3.skip").unlink()
    (new.F_DOSE / "cast_s3.skip").unlink()
    (new.F_DOSE / "HOLD_mera").write_text("x")
    check(all(new.state(("airline", "9999", c)) == "blocked" for c in expected if c.startswith("f_mera")), "HOLD_mera blocks MERA")
    (new.F_DOSE / "HOLD_mera").unlink()
    check(new.state(("airline", "9999", "f_cast_s0.5")) == "ready" and new.USER_LLM.get("f_cast_s0.5") == new.HAIKU_USER
          and new.USER_LLM.get("f_caa_s0.125") == new.HAIKU_USER, "R3 extension names: ungated, Haiku user")
    art = new.ART
    with tempfile.TemporaryDirectory() as empty:
        new.ART = Path(empty)
        st = {u[2]: new.state(u) for u in new.units()}
        check(st["f_detect"] == "ready" and all(v == "blocked" for k, v in st.items() if k != "f_detect"),
              "baselines blocked without artifacts, f_detect ready")
    new.ART = art
    check(new.affine("f_caa_s1") and new.affine("f_detect") and new.affine("h3_jlens") and not new.affine("detect"), "affine()")
    check(new.h3_take(("airline", "9999", "f_caa_s1"), cl, "5", U5, "w1") is True
          and new.h3_take(("airline", "9999", "f_sadi_s10"), cl, "2", U2, "w5") is False, "F units follow the task owner")
    check(all(u[0] == "airline" for u in new.h3_order(new.units(), cl, "5")) and new.h3_order(new.units(), cl, "2") == [],
          "h3_order: GPU 2 sees none of GPU 5's F task")
    ff = [c for c in expected if new.f_split(c)[0] in new.F_FULL_FORWARD]
    check(new.F_FULL_FORWARD == tuple(os.environ.get("F_FF", "sadi").split(",")), f"F_FULL_FORWARD {new.F_FULL_FORWARD}")
    takes = [new.sadi_slot(("airline", str(i), ff[0]), cl, "5", True) for i in range(3)]
    check(takes == [True, True, False], f"GPU 5: 2 full-forward slots ({takes})")
    check(new.sadi_slot(("airline", "7", ff[-1]), cl, "2", True) and not new.sadi_slot(("airline", "8", ff[0]), cl, "2", True),
          "GPU 2: 1 full-forward slot")
    check(new.sadi_slot(("airline", "1", "f_caa_s1"), cl, "5", True), "non-full-forward unit needs no slot")
    new.sadi_slot(("airline", "0", ff[0]), cl, "5", False)
    check(new.sadi_slot(("airline", "5", ff[0]), cl, "5", True), "slot freed by its holder is reusable")
    new.sadi_slot(("airline", "99", ff[0]), cl, "5", False)
    check(len(list(cl.glob("ff_slot_gpu5_*"))) == 2, "release by a non-holder is a no-op")
    new.h3_record(("airline", "9999", "f_caa_s1"), "5", U5, "w1", event="start")
    check((tmp / "h3_runs" / "airline_9999_f_caa_s1.jsonl").is_file(), "per-unit run metadata for F units")

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "claims").mkdir()
    (tmp / "logs").mkdir()
    tasks = [("airline", "901"), ("airline", "902"), ("airline", "903")]
    (tmp / "queue.txt").write_text("".join(f"{d} {t} {c}\n" for d, t in tasks for c in expected))
    (tmp / "f_dose").mkdir()
    for m, v in lad.items():
        for s in v[1:]:
            (tmp / "f_dose" / f"{m}_s{s:g}.open").write_text("x")
    ffpat = ",".join(f"/f_{m}_" for m in new.F_FULL_FORWARD)
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", SIM_POOL_DIR="tmp_f", SIM_FF=ffpat)
    procs = []
    for w, g in (("w1", "5"), ("w2", "5"), ("w3", "5"), ("w4", "5"), ("w5", "2")):
        procs.append(subprocess.Popen([sys.executable, str(R / "probe/sim_pool_h3.py"), w, str(tmp)],
                                      env=dict(env, CUDA_VISIBLE_DEVICES=g), stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True))
        time.sleep(0.2)
    outs = [p.communicate(timeout=600)[0] for p in procs]
    check(all(p.returncode == 0 for p in procs) and all("queue finished" in o for o in outs),
          f"sim: 5 workers exit 0 with queue finished ({[p.returncode for p in procs]})")
    if not all(p.returncode == 0 for p in procs):
        print(outs[0][-1500:])
    runs = {f.stem: [json.loads(x) for x in f.open()] for f in (tmp / "h3_runs").glob("*.jsonl")}
    names = [f"{d}_{t}_{c}" for d, t in tasks for c in expected]
    check(sorted(runs) == sorted(names) and all([e["event"] for e in runs[n]] == ["start", "done"] for n in names),
          f"sim: all {len(names)} units run exactly once")
    check(all("peak_gb" in runs[n][-1] for n in names), "sim: done events carry peak_gb")
    owners = {f"{d}_{t}": json.loads((tmp / "claims" / f"gpu_{d}_{t}.json").read_text())["gpu"] for d, t in tasks}
    check(all({e["gpu"] for c in expected for e in runs[f"{d}_{t}_{c}"]} == {owners[f"{d}_{t}"]} for d, t in tasks),
          f"sim: every task's 19 units on its owner GPU {owners}")
    conc = defaultdict(int)
    if (tmp / "sadi_conc.txt").exists():
        for line in (tmp / "sadi_conc.txt").read_text().split("\n"):
            if line.strip():
                g, n = line.split()
                conc[g] = max(conc[g], int(n))
    check(conc and all(conc[g] <= new.FF_SLOTS[g] for g in conc), f"sim: max concurrent full-forward units per GPU {dict(conc)} "
                                                                    f"<= {new.FF_SLOTS}")
    check(not [p for p in (tmp / "claims").iterdir() if p.is_dir()], "sim: no leftover claims or slots")

q = subprocess.run([sys.executable, str(R / "probe/build_f_queue.py"), str(R / "pilot/queue.txt"), "phase_s"],
                   capture_output=True, text=True)
check(q.returncode == 0, f"phase S queue build rc {q.returncode} {q.stderr[-300:]}")
lines = [ln.split("#")[0].split() for ln in q.stdout.splitlines() if ln.split("#")[0].strip()]
f_lines = [x for x in lines if x[2].startswith("f_")]
train = man["splits"]["train_task_ids"]
levels = [["f_detect"] + [new.f_name(m, lad[m][k]) for m in ("caa", "cast", "mera", "sadi", "iti", "austeer")]
          if k == 0 else [new.f_name(m, lad[m][k]) for m in ("caa", "cast", "mera", "sadi", "iti", "austeer")] for k in range(3)]
want = [("airline", t, c) for lv in levels for t in train for c in lv]
check(len(f_lines) == 456 and [tuple(x) for x in f_lines] == want and sorted({x[2] for x in f_lines}) == sorted(expected),
      "phase S (R1): 456 units in 3 dose levels (24 x 7, 24 x 6, 24 x 6), methods interleaved per task, manifest train order")
check(not any(x[2].startswith("h3_") for x in lines), "archived H3 units removed from the queue")
old_lines = [ln.split("#")[0].split() for ln in (R / "pilot/queue.txt").read_text().splitlines() if ln.split("#")[0].strip()]
check([x for x in lines if not x[2].startswith("f_")] == [x for x in old_lines if not x[2].startswith("h3_")],
      "all non-H3 queue units kept in order")

units = [("airline", t, c) for t in ("1", "2", "3") for c in expected]
rw = {u: 0.0 for u in units}
for t in ("1", "2"):
    rw[("airline", t, "f_detect")] = 1.0
    rw[("airline", t, "f_caa_s1")] = rw[("airline", t, "f_caa_s2")] = 1.0
rw[("airline", "1", "f_mera_s0.661")] = 1.0
rw[("airline", "3", "f_iti_s15")] = None
sel = fs.select(units, rw)
check(sel["methods"]["caa"]["chosen"] == "f_caa_s1", f"tie 2 vs 2 -> smaller strength ({sel['methods']['caa']['chosen']})")
check(sel["methods"]["mera"]["chosen"] is None and "fallback" in sel["methods"]["mera"], "MERA best 1 < f_detect 2 -> no steering")
check(sel["methods"]["sadi"]["chosen"] == "f_sadi_s5", "all-zero grid -> smallest strength")
check(sel["missing_or_failed"] == ["airline_3_f_iti_s15"], "missing unit listed (counts 0)")
check(sel["methods"]["caa"]["grid_edge"] is False and sel["methods"]["sadi"]["grid_edge"] is True, "grid-edge mark")

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "queue_s.txt").write_text(q.stdout)
    fake = {"methods": {"caa": {"chosen": "f_caa_s1"}, "cast": {"chosen": "f_cast_s1.5"}, "mera": {"chosen": None},
                        "sadi": {"chosen": "f_sadi_s5"}, "iti": {"chosen": "f_iti_s10"}, "austeer": {"chosen": "f_austeer_s50"}}}
    (tmp / "sel.json").write_text(json.dumps(fake))
    e = subprocess.run([sys.executable, str(R / "probe/build_f_queue.py"), str(tmp / "queue_s.txt"), "phase_e"],
                       capture_output=True, text=True, env=dict(os.environ, F_SELECTION=str(tmp / "sel.json")))
    check(e.returncode == 0 and e.stdout.startswith(q.stdout), f"phase E build rc {e.returncode} {e.stderr[-300:]}")
    el = [ln.split() for ln in e.stdout[len(q.stdout):].splitlines() if ln.strip() and not ln.startswith("#")]
    econds = ["f_detect", "f_caa_s1", "f_cast_s1.5", "f_sadi_s5", "f_iti_s10", "f_austeer_s50"]
    held = set(man["splits"]["validation_task_ids"]) | set(man["splits"]["evaluation_task_ids"])
    etasks = list(dict.fromkeys((d, t) for d, t, _ in el))
    check(len(el) == 6 * 76 and all([x[2] for x in el[i:i + 6]] == econds for i in range(0, len(el), 6)),
          f"phase E: {len(el)} units = 76 tasks x f_detect + 5 chosen (MERA fallback adds none), adjacent")
    check(sum(d == "airline" for d, _ in etasks) == 26 and {t for d, t in etasks if d == "airline"} == held
          and sum(d == "retail" for d, _ in etasks) == 50 and not any(d == "airline" and t in train for d, t in etasks),
          "phase E tasks: airline held-out 26 (no TRAIN) + retail 50")
    (tmp / "queue_e.txt").write_text(e.stdout)
    e2 = subprocess.run([sys.executable, str(R / "probe/build_f_queue.py"), str(tmp / "queue_e.txt"), "phase_e"],
                        capture_output=True, text=True, env=dict(os.environ, F_SELECTION=str(tmp / "sel.json")))
    check(e2.returncode != 0, "phase E refuses to append twice")
print("POOL_F_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

"""Synthetic test of the AMENDMENT grid-edge extension in f_select.py --per-method (+ f_dose's no-cascade rule for edge rungs)
(CPU, temp cwd; needs the v4.9 pool via F_POOL_DIR for F_EDGE_STRONG).
Pass 1: austeer (selected s10 before the amendment, arm queued, one arm unit running) -> un-finalized, 75 arm units held, s5 x 24
  appended; caa s0.5 (weak edge) -> s0.25 appended; mera s0.001 (strong edge) -> edge-limited, final + arm; sadi s20 (strong edge)
  -> waits (a live worker without caps=edge_strong); cast s0.25 (weak edge after 2 R3 steps) -> edge-limited, final + arm.
Pass 2: worker tagged -> sadi_s40 x 24 appended.
Then austeer_s5 runs 13/24 degenerate: f_dose marks it ineligible WITHOUT gate-skipping s20/s50; caa_s0.25 20/24.
Pass 3: austeer -> s10 again (not at the edge any more) -> final, held arm released, no second arm; caa -> s0.25 (edge) -> s0.125.
caa_s0.125 20/24 (ties s0.25 -> the weaker s0.125).  Pass 4: caa -> s0.125 at the edge after 2 steps -> edge-limited + arm.
Pass 5: idempotent.  Prints FSEL_EDGE_TESTS PASS."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
FSEL = os.environ.get("FSEL", str(R / "probe/f_select.py"))
FDOSE = os.environ.get("FDOSE", str(R / "probe/f_dose.py"))
train = json.loads((R / "jlens-causal-steering/configs/taubench_airline_official_baselines_qwen35_4b.json").read_text())["splits"]["train_task_ids"]
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


spec = importlib.util.spec_from_file_location("bfq", str(Path(FSEL).parent / "build_f_queue.py"))
bfq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bfq)
T = Path(tempfile.mkdtemp(prefix="fsel_edge_"))
os.chdir(T)
C, F, S = T / "claims", T / "f_dose", T / "sel"
for p in (C, F, S, C / "procs_gpu5"):
    p.mkdir(parents=True)
for g in ("caa_s1", "caa_s2", "austeer_s20", "austeer_s50", "mera_s0.331", "mera_s0.001", "sadi_s10", "sadi_s20"):
    (F / f"{g}.open").write_text("x\n")
(C / "procs_gpu5" / "wx").write_text(f"{os.getpid()}\n")


def result(c, t, ok, degenerate=False):
    d = T / "data/simulations/pilot/airline" / c / f"task_{t}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "results.json").write_text(json.dumps({"simulations": [{"id": "s1", "reward_info": {"reward": 1.0 if ok else 0.0},
                                                                  "termination_reason": "agent_stop"}]}))
    if degenerate:
        tel = T / "data/jlens-telemetry/pilot/airline" / c
        tel.mkdir(parents=True, exist_ok=True)
        rec = {"generated_ids": [0] * 4096, "generated_text": "x", "tool_calls": []}
        (tel / f"{t}-s1.jsonl").write_text("".join(json.dumps(dict(rec, turn_index=i)) + "\n" for i in range(2)))


def rung(c, ok, deg=0):
    for i, t in enumerate(train):
        result(c, t, i < ok, degenerate=i >= len(train) - deg)


plan = {"f_detect": 10, "f_austeer_s10": 14, "f_austeer_s20": 13, "f_austeer_s50": 2, "f_caa_s0.5": 19, "f_caa_s1": 15, "f_caa_s2": 12,
        "f_mera_s0.661": 10, "f_mera_s0.331": 12, "f_mera_s0.001": 15, "f_sadi_s5": 10, "f_sadi_s10": 12, "f_sadi_s20": 15,
        "f_cast_s1": 0, "f_cast_s0.5": 12, "f_cast_s0.25": 15}
hd = [ln for ln in (R / "pilot/queue.txt").read_text().splitlines() if ln.strip().endswith(" hdetect")]
text = "\n".join(hd + [f"airline {t} {c}" for c in list(plan) + ["f_cast_s1.5", "f_cast_s3"] for t in train]) + "\n"
text = bfq.phase_e_block(bfq.phase_e_block(text, ["f_detect"], "x"), ["f_austeer_s10"], "x")
(T / "queue.txt").write_text(text)
for c, ok in plan.items():
    rung(c, ok, deg=24 if c == "f_cast_s1" else 5 if c == "f_cast_s0.5" else 0)
for c in ("f_cast_s1.5", "f_cast_s3"):
    for t in train:
        (C / f"airline_{t}_{c}.skip").write_text("11-18 02:40 not run, degenerate at lower dose\n")
arm = [ln.split() for ln in text.splitlines() if not ln.startswith("#") and ln.endswith(" f_austeer_s10")
       and not (ln.split()[0] == "airline" and ln.split()[1] in train)]
(C / "_".join(arm[0])).mkdir()
(S / "austeer.json").write_text(json.dumps({"chosen": "f_austeer_s10", "grid_edge": True, "by_condition": {}, "notes": []}))
(S / "phase_e_f_detect.appended").write_text("x\n")


def sel():
    p = subprocess.run([sys.executable, FSEL, "--per-method", "--apply", "--queue", str(T / "queue.txt"), "--claims", str(C), "--sel-dir", str(S),
                        "--changes", str(T / "changes.md"), "--out", str(T / "f_selection.json"), "--fdose", str(F)],
                       capture_output=True, text=True, cwd=T)
    print(p.stdout.strip()[-900:], p.stderr.strip()[-1500:])
    return p.stdout


qn = lambda c: sum(1 for ln in (T / "queue.txt").read_text().splitlines() if not ln.startswith("#") and ln.endswith(f" {c}"))  # noqa: E731
held = lambda: sum("held: edge extension pending" in p.read_text() for p in C.glob("*_f_austeer_s10.skip"))  # noqa: E731
out = sel()
check(not (S / "austeer.json").exists() and list(S.glob("austeer.json.pre_edge_*")) and held() == 75 and (C / "_".join(arm[0])).is_dir()
      and qn("f_austeer_s5") == 24 and (F / "austeer_s5.edge").exists(), "pass 1 austeer: un-finalized, 75 arm units held (running one untouched), s5 x 24")
check(qn("f_caa_s0.25") == 24 and not (S / "caa.json").exists() and "caa: edge extension pending: f_caa_s0.25" in out, "pass 1 caa: s0.5 at the weak edge -> s0.25 x 24")
m = json.loads((S / "mera.json").read_text()) if (S / "mera.json").exists() else {}
check(m.get("chosen") == "f_mera_s0.001" and "no stronger rung defined for MERA" in m.get("edge", "") and qn("f_mera_s0.001") == 24 + 76,
      "pass 1 mera: s0.001 strong edge -> edge-limited (no stronger rung), final + arm")
check("sadi: waiting: strong-edge extension f_sadi_s40 due" in out and qn("f_sadi_s40") == 0, "pass 1 sadi: s20 strong edge -> waits for caps=edge_strong")
c = json.loads((S / "cast.json").read_text()) if (S / "cast.json").exists() else {}
check(c.get("chosen") == "f_cast_s0.25" and "after 2 extension step(s)" in c.get("edge", "") and qn("f_cast_s0.25") == 24 + 76,
      "pass 1 cast: s0.25 weak edge after 2 R3 steps -> edge-limited, final + arm")
(C / "procs_gpu5" / "wx").write_text(f"{os.getpid()} caps=edge_strong\n")
out = sel()
check(qn("f_sadi_s40") == 24 and (F / "sadi_s40.edge").exists(), "pass 2 sadi: s40 x 24 appended once every live worker has caps")
rung("f_austeer_s5", 10, deg=13)
rung("f_caa_s0.25", 20)
env = dict(os.environ)
d = subprocess.run([sys.executable, FDOSE, "--apply", "--claims", str(C), "--queue", str(T / "queue.txt"), "--fdose", str(F)],
                   capture_output=True, text=True, cwd=T, env=env)
print(d.stdout.strip()[-600:], d.stderr.strip()[-800:])
check((F / "austeer_s5.ineligible").exists() and not (F / "austeer_s20.skip").exists() and not (F / "austeer_s50.skip").exists(),
      "f_dose: degenerate edge rung austeer_s5 ineligible, no cascade onto s20/s50 gates")
out = sel()
a = json.loads((S / "austeer.json").read_text()) if (S / "austeer.json").exists() else {}
check(a.get("chosen") == "f_austeer_s10" and a.get("edge") == "not at the edge of its rungs" and held() == 0 and qn("f_austeer_s10") == 24 + 76,
      "pass 3 austeer: s10 again, not at the edge -> final, held arm released, no second arm")
check(qn("f_caa_s0.125") == 24 and not (S / "caa.json").exists(), "pass 3 caa: s0.25 wins at the weak edge -> s0.125 x 24")
rung("f_caa_s0.125", 20)
out = sel()
k = json.loads((S / "caa.json").read_text()) if (S / "caa.json").exists() else {}
check(k.get("chosen") == "f_caa_s0.125" and "after 2 extension step(s)" in k.get("edge", "") and qn("f_caa_s0.125") == 24 + 76,
      "pass 4 caa: s0.125 (tie with s0.25 -> weaker) at the edge after 2 steps -> edge-limited, final + arm")
before = ((T / "queue.txt").read_text(), (T / "changes.md").read_text())
sel()
check(((T / "queue.txt").read_text(), (T / "changes.md").read_text()) == before, "pass 5: idempotent")
print("FSEL_EDGE_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

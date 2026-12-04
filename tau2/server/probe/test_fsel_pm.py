"""Synthetic test of f_select.py --per-method --apply (CPU, temp cwd; the live queue is only read for its hdetect lines).
caa: 3 rungs done (8/12/12) -> f_caa_s1 (tie -> smaller); mera: best 7 < f_detect 10 -> no-steering fallback, no arm;
cast: s1 degenerate 24/24 (ineligible), s0.5 done -> f_cast_s0.5; sadi: s5 10/24 done -> waits (pending); austeer: s10
degenerate 6/24 with its R3 extension not queued -> waits (R3 due); iti: one .failed unit -> waits + one changes line.
Phase E: f_detect x 76 + caa_s1 x 76 + cast_s0.5 x 76 appended once in hdetect order; a second pass changes nothing.
Prints FSEL_PM_TESTS PASS."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
man = json.loads((R / "jlens-causal-steering/configs/taubench_airline_official_baselines_qwen35_4b.json").read_text())
train = man["splits"]["train_task_ids"]
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


T = Path(tempfile.mkdtemp(prefix="fsel_pm_"))
os.chdir(T)
hd = [ln for ln in (R / "pilot/queue.txt").read_text().splitlines() if ln.strip().endswith(" hdetect")]
conds = {"f_detect": 10, "f_caa_s0.5": 8, "f_caa_s1": 12, "f_caa_s2": 12, "f_mera_s0.661": 5, "f_mera_s0.331": 7,
         "f_mera_s0.001": 6, "f_cast_s1": 3, "f_cast_s0.5": 6, "f_cast_s0.25": 2, "f_sadi_s5": None, "f_austeer_s10": 9, "f_iti_s5": 9}
lines = hd + [f"airline {t} {c}" for c in conds for t in train]
(T / "queue.txt").write_text("\n".join(lines) + "\n")
(T / "claims").mkdir()
(T / "sel").mkdir()
(T / "sel" / "notes.json").write_text(json.dumps({"caa": ["note A"], "f_detect": ["note D"]}))


def result(c, t, r, degenerate=False):
    d = T / "data/simulations/pilot/airline" / c / f"task_{t}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "results.json").write_text(json.dumps({"simulations": [{"id": "s1", "reward_info": {"reward": r},
                                                                  "termination_reason": "agent_stop"}]}))
    if degenerate:
        tel = T / "data/jlens-telemetry/pilot/airline" / c
        tel.mkdir(parents=True, exist_ok=True)
        rec = {"generated_ids": [0] * 4096, "generated_text": "x", "tool_calls": []}
        (tel / f"{t}-s1.jsonl").write_text("".join(json.dumps(dict(rec, turn_index=i)) + "\n" for i in range(2)))


for c, total in conds.items():
    for i, t in enumerate(train):
        if c == "f_sadi_s5" and i >= 10:
            continue
        if c == "f_iti_s5" and i == 0:
            (T / "claims" / f"airline_{t}_{c}.failed").write_text("w x\n")
            continue
        result(c, t, 1.0 if total is not None and i < total else 0.0,
               degenerate=(c == "f_cast_s1") or (c == "f_austeer_s10" and i < 6))


def run():
    p = subprocess.run([sys.executable, os.environ.get("FSEL", str(R / "probe/f_select.py")), "--per-method", "--apply", "--queue", str(T / "queue.txt"),
                        "--claims", str(T / "claims"), "--sel-dir", str(T / "sel"), "--changes", str(T / "changes.md"),
                        "--out", str(T / "f_selection.json"), "--fdose", str(T / "fdose")], capture_output=True, text=True, cwd=T)
    print(p.stdout.strip()[-1500:], p.stderr.strip()[-1500:])
    return p.returncode


check(run() == 0, "pass 1 exit 0")
sel = {m: json.loads((T / "sel" / f"{m}.json").read_text()) for m in ("caa", "cast", "mera") if (T / "sel" / f"{m}.json").exists()}
check(sel.get("caa", {}).get("chosen") == "f_caa_s1", f"caa -> f_caa_s1 (tie with s2 -> smaller) ({sel.get('caa', {}).get('chosen')})")
check(sel.get("mera", {}).get("chosen") is None and "no steering" in sel.get("mera", {}).get("fallback", ""), "mera -> no-steering fallback")
check(sel.get("cast", {}).get("chosen") == "f_cast_s0.5" and "f_cast_s1" in sel.get("cast", {}).get("ineligible", {}),
      "cast -> f_cast_s0.5, s1 ineligible (R4)")
check(not any((T / "sel" / f"{m}.json").exists() for m in ("sadi", "austeer", "iti")), "sadi / austeer / iti not selected")
check(sel.get("caa", {}).get("notes") == ["note A"], f"caa record carries the static note only ({sel.get('caa', {}).get('notes')})")
check(any(x.startswith("f_cast_s1: CAP rate 24/24 >= 2x f_detect") for x in sel.get("cast", {}).get("notes", []))
      and not any("f_cast_s0.5" in x for x in sel.get("cast", {}).get("notes", [])), "cast record: dynamic CAP >= 2x f_detect note on s1 only")
q = (T / "queue.txt").read_text().splitlines()
pe = [ln for ln in q if ln and not ln.startswith("#") and ln.split()[2].startswith("f_") and not (ln.split()[0] == "airline" and ln.split()[1] in train)]
by = {c: [ln for ln in pe if ln.split()[2] == c] for c in ("f_detect", "f_caa_s1", "f_cast_s0.5")}
check(len(pe) == 228 and all(len(v) == 76 for v in by.values()), f"phase E: 3 x 76 units appended ({len(pe)}; {[len(v) for v in by.values()]})")
order = [tuple(ln.split()[:2]) for ln in hd if ln.split()[0] == "retail" or ln.split()[1] not in train]
order = list(dict.fromkeys(order))
check([tuple(ln.split()[:2]) for ln in by["f_detect"]] == order, "phase E tasks in hdetect order (airline held-out + retail interleaved)")
check(sum(ln.startswith("retail") for ln in by["f_caa_s1"]) == 50, "50 retail + 26 airline per arm")
ch = (T / "changes.md").read_text()
check(ch.count("per-method selection and phase-E append (scheduling)") == 4 and "iti waits for failed TRAIN units" in ch,
      "changes.md: 3 selections + f_detect arm + iti failed-wait line")
out = subprocess.run([sys.executable, os.environ.get("FSEL", str(R / "probe/f_select.py")), "--per-method", "--queue", str(T / "queue.txt"),
                      "--claims", str(T / "claims"), "--sel-dir", str(T / "sel"), "--changes", str(T / "changes.md"), "--fdose", str(T / "fdose")],
                     capture_output=True, text=True, cwd=T).stdout
check("sadi: waiting: 14 pending" in out and "austeer: waiting: 0 pending, R3 extension due" in out and "iti: waiting: 0 pending, FAILED" in out,
      "status: sadi pending, austeer R3 due, iti FAILED")
before = (T / "queue.txt").read_text()
check(run() == 0 and (T / "queue.txt").read_text() == before and (T / "changes.md").read_text() == ch, "pass 2: idempotent (no new append / log)")
check(not (T / "f_selection.json").exists(), "combined f_selection.json only when all six are selected")
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("fsel_under_test", os.environ.get("FSEL", str(R / "probe/f_select.py")))
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)
tu = [("airline", str(i), c) for i in range(4) for c in ("f_detect", "f_mera_s0.661", "f_mera_s0.331", "f_mera_s0.001", "f_caa_s1", "f_caa_s2")]
wins = {"f_detect": 1, "f_mera_s0.661": 3, "f_mera_s0.331": 3, "f_mera_s0.001": 2, "f_caa_s1": 2, "f_caa_s2": 2}
rw = {u: 1.0 if int(u[1]) < wins[u[2]] else 0.0 for u in tu}
out = fs.select(tu, rw)
check(out["methods"]["mera"]["chosen"] == "f_mera_s0.661", f"MERA tie 0.661 vs 0.331 -> the weaker dose, larger alpha ({out['methods']['mera']['chosen']})")
check(out["methods"]["caa"]["chosen"] == "f_caa_s1", "caa tie s1 vs s2 -> the weaker dose s1")
tu2 = [("airline", str(i), c) for i in range(4) for c in ("f_detect", "f_cast_s1", "f_cast_s0.5", "f_cast_s0.25", "f_cast_s1.5")]
rw2 = {u: (None if u[2] == "f_cast_s1.5" else 0.0) for u in tu2}
inel2 = {"f_cast_s1": "degenerate in 24/24 episodes (R4)", "f_cast_s0.5": "R2: not (fully) run - degenerate at this or a lower dose",
         "f_cast_s0.25": "degenerate in 14/24 episodes (R4)", "f_cast_s1.5": "R2: not (fully) run - degenerate at this or a lower dose"}
fb = fs.select(tu2, rw2, inel2)["methods"]["cast"]
check(fb["chosen"] is None and fb.get("fallback") == "CAST: no non-degenerate strength on this agent (s1, s0.5, s0.25 all ≥ 50% degenerate; s1.5 not run)",
      f"CAST with every run rung ineligible -> no arm, h-04 wording ({fb.get('fallback')})")
print("FSEL_PM_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

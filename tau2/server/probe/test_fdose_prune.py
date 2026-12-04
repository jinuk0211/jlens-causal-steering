"""Synthetic test of the f_dose selection-determined skip (h-04 11-18 09:2x) + f_select's partial label (CPU, temp cwd).
caa: s0.5 19/24, s1 15/24 complete; s2 14 done 9 ok, 2 running, 8 unclaimed -> best 19 = 19, tie to s0.5 -> 8 skipped, running
  untouched, caa_s2.partial.
austeer: s10 14, s20 14 complete; s50 14 done 2 ok, 9 unclaimed + 1 .failed -> best 12 < 14 -> 9 + the failed one skipped.
mera: s0.001 best 14 ties the WEAKER s0.661 (alpha descending = weaker first) -> skipped; mera then selects f_mera_s0.661.
sadi: s10 best 20 ties s5 but its R2 verdict (5 done) still gates s20 -> stays.
iti: s5 best 14 ties the HIGHER s10 (a tie would go to s5) -> stays; s15 best 18 > 14 -> stays.
Pass 2 is idempotent; f_select --per-method then selects austeer s20 (15, a middle rung: no edge extension) with s50 labelled partial and the
skipped failed unit not blocking, while caa still waits for its 2 running s2 units.  Prints FDOSE_PRUNE_TESTS PASS."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
train = json.loads((R / "jlens-causal-steering/configs/taubench_airline_official_baselines_qwen35_4b.json").read_text())["splits"]["train_task_ids"]
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


T = Path(tempfile.mkdtemp(prefix="fdose_prune_"))
os.chdir(T)
C = T / "claims"
C.mkdir()
F = T / "f_dose"
F.mkdir()
for g in ("caa_s1", "caa_s2", "austeer_s20", "austeer_s50", "mera_s0.331", "mera_s0.001", "sadi_s10", "iti_s10", "iti_s15"):
    (F / f"{g}.open").write_text("x\n")
hd = [ln for ln in (R / "pilot/queue.txt").read_text().splitlines() if ln.strip().endswith(" hdetect")]
plan = {  # cond: (done, successes, running, failed); the rest unclaimed
    "f_detect": (24, 10, 0, 0), "f_caa_s0.5": (24, 19, 0, 0), "f_caa_s1": (24, 15, 0, 0), "f_caa_s2": (14, 9, 2, 0),
    "f_austeer_s10": (24, 14, 0, 0), "f_austeer_s20": (24, 15, 0, 0), "f_austeer_s50": (14, 2, 0, 1),
    "f_mera_s0.661": (24, 14, 0, 0), "f_mera_s0.331": (24, 10, 0, 0), "f_mera_s0.001": (14, 4, 0, 0),
    "f_sadi_s5": (24, 20, 0, 0), "f_sadi_s10": (5, 1, 0, 0), "f_sadi_s20": (0, 0, 0, 0),
    "f_iti_s5": (20, 10, 0, 0), "f_iti_s10": (24, 14, 0, 0), "f_iti_s15": (10, 4, 0, 0)}
(T / "queue.txt").write_text("\n".join(hd + [f"airline {t} {c}" for c in plan for t in train]) + "\n")
for c, (done, ok, run, failed) in plan.items():
    for i, t in enumerate(train):
        if i < done:
            d = T / "data/simulations/pilot/airline" / c / f"task_{t}"
            d.mkdir(parents=True, exist_ok=True)
            (d / "results.json").write_text(json.dumps({"simulations": [{"id": "s1", "reward_info": {"reward": 1.0 if i < ok else 0.0},
                                                                          "termination_reason": "agent_stop"}]}))
        elif i < done + run:
            (C / f"airline_{t}_{c}").mkdir()
        elif i < done + run + failed:
            (C / f"airline_{t}_{c}.failed").write_text("w x\n")


def dose():
    p = subprocess.run([sys.executable, str(Path(os.environ.get("FDOSE", R / "probe/f_dose.py"))), "--apply", "--claims", str(C),
                        "--queue", str(T / "queue.txt"), "--fdose", str(F)], capture_output=True, text=True, cwd=T)
    print(p.stdout.strip()[-1200:], p.stderr.strip()[-1500:])
    return p


p = dose()
check(p.returncode == 0, "pass 1 exit 0")
sk = lambda c: sorted(t for t in train if (C / f"airline_{t}_{c}.skip").exists())  # noqa: E731
check(len(sk("f_caa_s2")) == 8 and all((C / f"airline_{t}_f_caa_s2").is_dir() for t in train[14:16]) and (F / "caa_s2.partial").exists(),
      f"caa_s2: 8 unclaimed skipped, 2 running untouched, partial marker ({len(sk('f_caa_s2'))})")
check("best case 19/24 vs f_caa_s0.5 19/24" in (C / f"airline_{train[16]}_f_caa_s2.skip").read_text(), "caa_s2 skip reason names the bound")
check(len(sk("f_austeer_s50")) == 10 and (C / f"airline_{train[14]}_f_austeer_s50.failed").exists() and (F / "austeer_s50.partial").exists(),
      f"austeer_s50: 9 unclaimed + 1 failed skipped (.failed kept), partial ({len(sk('f_austeer_s50'))})")
check(len(sk("f_mera_s0.001")) == 10 and (F / "mera_s0.001.partial").exists()
      and "best case 14/24 vs f_mera_s0.661 14/24" in (C / f"airline_{train[20]}_f_mera_s0.001.skip").read_text(),
      "mera_s0.001: best 14 ties the weaker s0.661 -> skipped (dose order, larger alpha wins ties)")
check(not sk("f_sadi_s10"), "sadi_s10 stays: its open R2 verdict still gates s20")
check(not sk("f_iti_s5") and not sk("f_iti_s15"), "iti_s5 (tie would go to s5) and iti_s15 (best 18 > 14) stay")
p2 = dose()
check(p2.returncode == 0 and "NEW" not in p2.stdout, "pass 2: no new decisions")
sel = subprocess.run([sys.executable, str(Path(os.environ.get("FSEL", R / "probe/f_select.py"))), "--per-method", "--apply", "--queue",
                      str(T / "queue.txt"), "--claims", str(C), "--sel-dir", str(T / "sel"), "--changes", str(T / "changes.md"),
                      "--out", str(T / "f_selection.json"), "--fdose", str(F)], capture_output=True, text=True, cwd=T)
print(sel.stdout.strip()[-800:], sel.stderr.strip()[-1500:])
rec = json.loads((T / "sel/austeer.json").read_text()) if (T / "sel/austeer.json").exists() else {}
check(rec.get("chosen") == "f_austeer_s20" and rec.get("ineligible", {}).get("f_austeer_s50", "").startswith("partial"),
      f"austeer selected s20 with s50 labelled partial ({rec.get('chosen')}, {rec.get('ineligible')})")
check(any("f_austeer_s50 partial" in x for x in rec.get("notes", [])), "austeer record note: s50 partial")
check("caa: waiting: 2 pending" in sel.stdout, "caa waits for its 2 running s2 units")
q = (T / "queue.txt").read_text().splitlines()
mrec = json.loads((T / "sel/mera.json").read_text()) if (T / "sel/mera.json").exists() else {}
check(mrec.get("chosen") == "f_mera_s0.661" and mrec.get("ineligible", {}).get("f_mera_s0.001", "").startswith("partial")
      and any("[GRID EDGE] selected at the weak edge of the tested range; reported, not extended" in x for x in mrec.get("notes", []))
      and not any(ln.endswith(" f_mera_s0.7") for ln in q),
      f"mera selected s0.661 (weak edge: descriptive note only, no extension) with s0.001 partial ({mrec.get('chosen')})")
print("FDOSE_PRUNE_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))

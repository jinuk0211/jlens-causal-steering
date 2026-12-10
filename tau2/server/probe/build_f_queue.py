"""F-run queue.  Usage: python build_f_queue.py <queue.txt> phase_s|phase_e  (prints the new queue).
phase_s: the archived H3-C block (h3_* lines, outputs moved to pilot_h3_gated/) is replaced by one comment line, then the
phase S block is appended: for every airline TRAIN task (manifest splits.train_task_ids, in order) f_detect and the six
official baselines x their manifest strength grid, adjacent per task (19 units per task, 456).
phase_e (h-04 20:05: right after the automatic phase S selection, not waiting for J5): f_detect + each baseline at its
selected strength (artifacts/f_selection.json, or $F_SELECTION; MERA's fallback = no steering adds no unit) on airline
held-out 26 (manifest validation + evaluation ids) + retail 50 (the hdetect retail tasks), tasks in the hdetect order,
conditions adjacent per task."""

import json
import os
import sys
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
MANIFEST = R / "jlens-causal-steering/configs/taubench_airline_official_baselines_qwen35_4b.json"
METHODS = ("caa", "cast", "mera", "sadi", "iti", "austeer")


def f_conds():
    spec = json.loads(MANIFEST.read_text())["failure_modes"]["tool_call_error"]["methods"]
    return ["f_detect"] + [f"f_{m}_s{float(s):g}" for m in METHODS for s in spec[m]["strengths"]]


def main():
    path, mode = Path(sys.argv[1]), sys.argv[2]
    if mode == "phase_e":
        return phase_e(path)
    if mode != "phase_s":
        raise SystemExit(f"unknown mode {mode}")
    lines = path.read_text().splitlines()
    assert not any(ln.split()[2].startswith("f_") for ln in lines if ln.strip() and not ln.startswith("#")), "already has f_ units"
    out, dropped = [], 0
    for ln in lines:
        body = ln.split("#")[0].strip()
        if body and body.split()[2].startswith("h3_"):
            dropped += 1
            continue
        if ln.startswith("# H3-C"):
            continue
        out.append(ln)
    train = json.loads(MANIFEST.read_text())["splits"]["train_task_ids"]
    assert len(train) == 24
    out.append(f"# H3-C ({dropped} units) stopped 11-17 19:27 (user); its outputs/claims archived as pilot_h3_gated / "
               "claims_archive_h3_gated (ablation: baselines under the J-lens trigger)")
    out.append("# F-run phase S (fork, h-04; user decision 11-17 19:35; PLAN.md F-run): airline TRAIN 24 x f_detect + 6 official "
               "baselines as published (always on, own scope/gates) x manifest strength grid; Haiku user, no max_time")
    for level, conds in enumerate(dose_levels()):
        out.append(f"# phase S dose level {level} (h-04 R1: ascending dose; a higher rung runs once probe/f_dose.py opens it): "
                   + " ".join(conds))
        for t in train:
            for c in conds:
                out.append(f"airline {t} {c}")
    sys.stdout.write("\n".join(out) + "\n")


def dose_levels():
    """Level 0 = f_detect + every method's lowest-dose rung, then each method's next rung (MERA: alpha descending,
    since its strength is the abstention threshold)."""
    spec = json.loads(MANIFEST.read_text())["failure_modes"]["tool_call_error"]["methods"]
    ladders = {m: sorted(float(s) for s in spec[m]["strengths"]) for m in METHODS}
    ladders["mera"] = ladders["mera"][::-1]
    rungs = max(len(v) for v in ladders.values())
    return [(["f_detect"] if k == 0 else []) + [f"f_{m}_s{ladders[m][k]:g}" for m in METHODS if k < len(ladders[m])]
            for k in range(rungs)]


def phase_e_order(text):
    """(airline held-out 26 + retail 50 tasks in hdetect order, units of those tasks already queued)"""
    man = json.loads(MANIFEST.read_text())
    train = set(man["splits"]["train_task_ids"])
    held = set(man["splits"]["validation_task_ids"]) | set(man["splits"]["evaluation_task_ids"])
    assert len(held) == 26 and not held & train
    order, existing = [], set()
    for line in text.splitlines():
        body = line.split("#")[0].strip()
        if body:
            d, t, c = body.split()
            if c == "hdetect" and (d == "retail" or t in held) and (d, t) not in order:
                order.append((d, t))
            if c.startswith("f_") and (d == "retail" or t in held):
                existing.add((d, t, c))
    assert len(order) == 76 and sum(d == "airline" for d, _ in order) == 26, len(order)
    return order, existing


def phase_e_block(text, conds, note):
    """text + one phase E block (h-04 11-18 08:5x per-method append): `conds` x the 76 phase E tasks in hdetect order."""
    order, existing = phase_e_order(text)
    clash = [(d, t, c) for d, t in order for c in conds if (d, t, c) in existing]
    assert not clash, f"phase E units already queued: {clash[:3]}"
    nl = chr(10)
    out = text if text.endswith(nl) else text + nl
    out += f"# F-run phase E (per-method append, h-04 11-18 08:5x): airline held-out 26 + retail 50 x {' '.join(conds)}; {note}" + nl
    for d, t in order:
        for c in conds:
            out += f"{d} {t} {c}" + nl
    return out


def phase_e(path):
    text = path.read_text()
    man = json.loads(MANIFEST.read_text())
    train = set(man["splits"]["train_task_ids"])
    held = set(man["splits"]["validation_task_ids"]) | set(man["splits"]["evaluation_task_ids"])
    assert len(held) == 26 and not held & train
    sel = json.loads(Path(os.environ.get("F_SELECTION", R / "artifacts/f_selection.json")).read_text())
    conds = ["f_detect"] + [sel["methods"][m]["chosen"] for m in METHODS if sel["methods"][m]["chosen"]]
    order, existing = [], set()
    for line in text.splitlines():
        body = line.split("#")[0].strip()
        if body:
            d, t, c = body.split()
            if c == "hdetect" and (d == "retail" or t in held) and (d, t) not in order:
                order.append((d, t))
            if c.startswith("f_") and (d == "retail" or t in held):
                existing.add((d, t, c))
    assert not existing, "phase E units already queued"
    assert len(order) == 76 and sum(d == "airline" for d, _ in order) == 26, len(order)
    nl = chr(10)
    out = text if text.endswith(nl) else text + nl
    fallback = [m for m in METHODS if not sel["methods"][m]["chosen"]]
    out += ("# F-run phase E (fork, h-04 20:05): airline held-out 26 + retail 50 x " + " ".join(conds)
            + (f"; no-steering fallback (= f_detect, no units): {fallback}" if fallback else "") + nl)
    for d, t in order:
        for c in conds:
            out += f"{d} {t} {c}" + nl
    sys.stdout.write(out)


if __name__ == "__main__":
    main()

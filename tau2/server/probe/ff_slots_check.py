"""GPU-5 phase-E FF slot rule (h-04 11-18 17:2x), re-evaluated every f_loop2 pass (called from gpu2_retail_check.py): with at
least 5 retail FF units carrying peak_gb in pilot/h3_runs and 3 x (max FF peak over airline + retail + 0.5) <= 45 GiB, phase-E FF
units may use the third GPU-5 FF slot (pool v4.13 reads artifacts/ff_phase_e_slots.json); otherwise 2.  Every change of the
decision is one changes.md line with the measured peaks.  Usage: python ff_slots_check.py [--apply]"""

import argparse
import json
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
OUT = R / "artifacts/ff_phase_e_slots.json"
FF = ("sadi", "iti", "cast")
BAR, CTX, MIN_RETAIL = 45.0, 0.5, 5


def run(apply):
    rows = []
    for f in (R / "pilot/h3_runs").glob("*_f_*.jsonl"):
        for x in f.open():
            e = json.loads(x)
            c = e["unit"].split("_", 2)[2]
            if e.get("event") == "done" and e.get("peak_gb") is not None and c[2:].rpartition("_s")[0] in FF:
                rows.append((float(e["peak_gb"]), e["unit"]))
    if not rows:
        print("ff phase-E slots: no FF peaks yet")
        return
    ret = sorted(r for r in rows if r[1].startswith("retail_"))
    mx = max(rows)
    bound = 3 * (mx[0] + CTX)
    slots = 3 if len(ret) >= MIN_RETAIL and bound <= BAR else 2
    why = (f"{len(ret)} retail FF units with peaks" + (f" (max {ret[-1][0]:.2f} GiB {ret[-1][1]})" if ret else "")
           + f", max FF peak over airline + retail {mx[0]:.2f} GiB ({mx[1]}) -> 3 x ({mx[0]:.2f} + {CTX}) = {bound:.2f} GiB vs {BAR}")
    prev = json.loads(OUT.read_text()) if OUT.exists() else None
    msg = f"ff phase-E slots: {slots} ({why})"
    print(msg)
    if apply and (prev is None or prev.get("slots") != slots):
        OUT.write_text(json.dumps({"slots": slots, "retail_n": len(ret), "max_peak_gib": mx[0], "max_unit": mx[1],
                                   "bound_gib": round(bound, 2), "time": time.strftime("%m-%d %H:%M")}, indent=1))
        with (R / "reserve/changes.md").open("a") as fh:
            fh.write(f"- {time.strftime('%m-%d %H:%M')} [tau2-pilot fork] GPU-5 phase-E FF slots -> {slots} (h-04 17:2x rule: >= {MIN_RETAIL} "
                     f"retail FF peaks and 3 x (max FF peak + {CTX}) <= {BAR} GiB; pool v4.13 reads artifacts/ff_phase_e_slots.json): {why}\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    run(ap.parse_args().apply)

"""GPU-2 retail memory rule (h-04 11-18 08:0x / 08:5x), decided once: after the first 3 retail F-run units finished on GPU 2
(pool v4.7 done records carry peak_gb and reserved_after_gb), margin = capacity - (max retail peak_gb + overhead) - (max
reserved_after_gb of a GPU-2 process + overhead), i.e. one retail unit at its peak next to the other GPU-2 process at its
resident size.  capacity = 23.40 GiB (A5000: nvidia-smi 23.99 GiB minus the 0.59 GiB the A6000 showed between nvidia-smi and
torch), overhead = 0.5 GiB per process (CUDA context + allocator slack).  margin < 2 GiB -> STOP_w6 (GPU 2 runs one process
for retail; w6 is not restarted) + changes.md line; else one OK line.  The 2-units-at-peak margin is printed for info.
artifacts/gpu2_retail_check.json records the decision.  Usage: python gpu2_retail_check.py [--apply]"""

import argparse
import json
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
CAP, OVER, NEED, FIRST = 23.40, 0.5, 2.0, 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    __import__("ff_slots_check").run(args.apply)  # h-04 17:2x GPU-5 phase-E FF slot rule, every pass
    out = R / "artifacts/gpu2_retail_check.json"
    if out.exists():
        print("gpu2 retail check: decided " + json.loads(out.read_text())["decision"])
        return
    recs, resident = [], []
    for f in (R / "pilot/h3_runs").glob("*_f_*.jsonl"):
        for x in f.open():
            e = json.loads(x)
            if e.get("event") != "done" or e.get("gpu") != "2" or e.get("reserved_after_gb") is None:
                continue
            resident.append(e["reserved_after_gb"])
            if e["unit"].startswith("retail_"):
                recs.append(e)
    recs.sort(key=lambda e: e["time"])
    if len(recs) < FIRST:
        print(f"gpu2 retail check: waiting ({len(recs)}/{FIRST} retail units with v4.7 memory records on GPU 2)")
        return
    peak = max(e["peak_gb"] for e in recs[:FIRST])
    res = max(resident)
    margin = CAP - (peak + OVER) - (res + OVER)
    both = CAP - 2 * (peak + OVER)
    decision = "one process for retail (STOP_w6)" if margin < NEED else "two processes OK"
    msg = (f"GPU-2 retail memory rule (h-04): first {FIRST} retail units on GPU 2 {[e['unit'] for e in recs[:FIRST]]}: max peak "
           f"{peak:.2f} GiB, max resident (reserved_after) {res:.2f} GiB -> margin {margin:.2f} GiB (capacity {CAP} - each +{OVER}"
           f" overhead; both at peak: {both:.2f}) -> {decision}")
    print(msg)
    if args.apply:
        if margin < NEED:
            (R / "pilot/STOP_w6").touch()
        out.write_text(json.dumps({"decision": decision, "margin_gib": round(margin, 2), "peak_gib": peak, "resident_gib": res,
                                   "units": [e["unit"] for e in recs[:FIRST]], "time": time.strftime("%m-%d %H:%M")}, indent=1))
        with (R / "reserve/changes.md").open("a") as fh:
            fh.write(f"- {time.strftime('%m-%d %H:%M')} [tau2-pilot fork] {msg}\n")


if __name__ == "__main__":
    main()

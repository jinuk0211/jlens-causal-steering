"""Print queue.txt with an H3-C block appended.  Usage: python build_h3_queue.py <queue.txt> [main|sadi].
main: for every hdetect task (airline 50 + retail 50, the hdetect order) the five h3 conditions without SADI, adjacent.
sadi: the 100 h3_sadi units (same task order), after the SADI chunked-prefill fix passed its equivalence gate."""

import sys
from pathlib import Path

MAIN = ("h3_detect", "h3_jlens", "h3_caa", "h3_iti", "h3_austeer")
mode = sys.argv[2] if len(sys.argv) > 2 else "main"
text = Path(sys.argv[1]).read_text()
hd, conds = [], set()
for line in text.splitlines():
    line = line.split("#")[0].strip()
    if line:
        d, t, c = line.split()
        conds.add(c)
        if c == "hdetect" and (d, t) not in hd:
            hd.append((d, t))
assert len(hd) == 100 and sum(d == "airline" for d, _ in hd) == 50, len(hd)
sys.stdout.write(text if text.endswith("\n") else text + "\n")
if mode == "main":
    assert not any(c.startswith("h3_") for c in conds), "queue already has h3 units"
    print("# H3-C (fork, h-04, user-approved 11-17 17:42; PLAN.md H3-C): h3_detect/jlens/caa/iti/austeer = the existing "
          "interventions, Claude Haiku user, no max_time, never skipped; every unit of a task on the GPU that owns it")
    for d, t in hd:
        for c in MAIN:
            print(f"{d} {t} {c}")
elif mode == "sadi":
    assert set(MAIN) <= conds and "h3_sadi" not in conds, "needs the main h3 block and no h3_sadi yet"
    print("# H3-C h3_sadi (after the chunk-aware SADI fix passed its equivalence gate; pinned to each task's owning GPU)")
    for d, t in hd:
        print(f"{d} {t} h3_sadi")
else:
    raise SystemExit(f"unknown mode {mode}")

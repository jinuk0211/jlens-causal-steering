"""F-run pool v4.12 on top of v4.11 (anchored; scheduling only, no decision change, h-04 11-18 11:5x): on GPU 5 a PHASE-S
full-forward unit may take a third FF slot (FF_SLOTS_S_EXTRA); a phase-E FF unit starts only while fewer than FF_SLOTS (2) slots
are held in total (retail FF peaks not measured yet).  Slots are taken under a mutex so the count is exact.  The CAST caps (strict
1, relaxed up to FF_SLOTS = 2) and GPU 2 (1 exclusive slot, makespan rule) are unchanged.  Measured before the change: max FF peak
on GPU 5 12.90 GiB (cast; sadi 12.86, iti 12.57), max reserved_after 7.88 GiB -> 3 x (12.90 + 0.5) = 40.2 GiB <= 45 of 47.4.
Usage: python patch_pool_f412.py <pool.py>"""

import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text()


def sub(old, new):
    global text
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"anchor matched {n} times: {old[:80]!r}")
    text = text.replace(old, new)


sub('METHOD_CAP = ("cast",)', 'FF_SLOTS_S_EXTRA = {"5": 1}  # h-04 11:5x: phase-S FF units may use a third GPU-5 FF slot\nMETHOD_CAP = ("cast",)')

sub('''    slots = [claims / f"ff_slot_gpu{gpu}_{k}" for k in range(FF_SLOTS.get(gpu, 1))]
''', '''    slots = [claims / f"ff_slot_gpu{gpu}_{k}" for k in range(FF_SLOTS.get(gpu, 1) + FF_SLOTS_S_EXTRA.get(gpu, 0))]
    limit = FF_SLOTS.get(gpu, 1) + (FF_SLOTS_S_EXTRA.get(gpu, 0) if phase_rank(u) == 0 else 0)
''')

sub('''        for slot in slots:
            try:
                os.mkdir(slot)
            except FileExistsError:
                continue
            (slot / "unit").write_text(unit_name(u))
            return True
''', '''        smutex = _ffx_mutex(claims, f"slot{gpu}")
        try:
            if sum(s.exists() for s in slots) < limit:
                for slot in slots:
                    try:
                        os.mkdir(slot)
                    except FileExistsError:
                        continue
                    (slot / "unit").write_text(unit_name(u))
                    return True
        finally:
            shutil.rmtree(smutex, ignore_errors=True)
''')

path.write_text(text)
print("patched", path)

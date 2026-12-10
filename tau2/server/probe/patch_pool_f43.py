"""F-run pool v4.3 on top of v4.2 (anchored; scheduling only, no decision change, h-04 23:xx): at most one f_cast unit per GPU
at a time (METHOD_CAP; claims/cap_cast_gpu<g>/), so degenerating CAST units (~1 h each) cannot hold both GPU-5 full-forward
slots and starve sadi/iti.  The cap is taken inside sadi_slot() before the full-forward slot and released with it; a refused
claim is released and the worker takes the next eligible unit.  Usage: python patch_pool_f43.py <pool.py>"""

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


sub('FF_EXCLUSIVE = ("2",)',
    'METHOD_CAP = ("cast",)  # h-04: at most one unit of these methods per GPU at a time (scheduling only)\n'
    'FF_EXCLUSIVE = ("2",)')

sub('''    slots = [claims / f"ff_slot_gpu{gpu}_{k}" for k in range(FF_SLOTS.get(gpu, 1))]
    if take:
        for slot in slots:
            try:
                os.mkdir(slot)
            except FileExistsError:
                continue
            (slot / "unit").write_text(unit_name(u))
            return True
        ffx(u, claims, gpu, False, ff)
        return False
    for slot in slots:
''', '''    slots = [claims / f"ff_slot_gpu{gpu}_{k}" for k in range(FF_SLOTS.get(gpu, 1))]
    method = f_split(u[2])[0]
    cap = claims / f"cap_{method}_gpu{gpu}" if method in METHOD_CAP else None
    if take:
        if cap is not None:
            try:
                os.mkdir(cap)
            except FileExistsError:
                ffx(u, claims, gpu, False, ff)
                return False
            (cap / "unit").write_text(unit_name(u))
        for slot in slots:
            try:
                os.mkdir(slot)
            except FileExistsError:
                continue
            (slot / "unit").write_text(unit_name(u))
            return True
        if cap is not None:
            shutil.rmtree(cap, ignore_errors=True)
        ffx(u, claims, gpu, False, ff)
        return False
    if cap is not None:
        try:
            if (cap / "unit").read_text() == unit_name(u):
                shutil.rmtree(cap, ignore_errors=True)
        except FileNotFoundError:
            pass
    for slot in slots:
''')

path.write_text(text)
print("patched", path)

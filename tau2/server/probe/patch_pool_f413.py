"""F-run pool v4.13 on top of v4.12 (anchored; scheduling only, h-04 11-18 17:2x): phase-E FF units on GPU 5 also get the third
FF slot while artifacts/ff_phase_e_slots.json says "slots": 3 (written by probe/ff_slots_check.py from the measured FF peaks,
re-evaluated every f_loop2 pass; read here with a 60 s cache; missing / 2 -> phase E stays at 2).  CAST caps, GPU 2 and MAX_PROCS
unchanged.  Usage: python patch_pool_f413.py <pool.py>"""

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


sub('def sadi_slot(u: tuple, claims: Path, gpu: str, take: bool, cast_relax: bool = False) -> bool:',
    '''_PE = {"t": 0.0, "ok": False}


def phase_e_extra() -> bool:
    """h-04 17:2x: phase-E FF units get the extra GPU-5 slot while artifacts/ff_phase_e_slots.json says 3 (cached 60 s)."""
    if time.time() - _PE["t"] > 60:
        try:
            _PE["ok"] = json.loads((ART / "ff_phase_e_slots.json").read_text()).get("slots") == 3
        except (FileNotFoundError, ValueError):
            _PE["ok"] = False
        _PE["t"] = time.time()
    return _PE["ok"]


def sadi_slot(u: tuple, claims: Path, gpu: str, take: bool, cast_relax: bool = False) -> bool:''')

sub('    limit = FF_SLOTS.get(gpu, 1) + (FF_SLOTS_S_EXTRA.get(gpu, 0) if phase_rank(u) == 0 else 0)\n',
    '    limit = FF_SLOTS.get(gpu, 1) + (FF_SLOTS_S_EXTRA.get(gpu, 0) if phase_rank(u) == 0 or phase_e_extra() else 0)\n')

path.write_text(text)
print("patched", path)

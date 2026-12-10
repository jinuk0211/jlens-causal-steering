"""F-run pool v4.10 on top of v4.8 (anchored; scheduling only, no decision change, h-04 11-18 10:0x): the CAST cap relaxes to the
GPU's FF slot count (GPU 5: 2; GPU 2: 1, exclusive anyway) whenever the claiming worker sees no claimable non-CAST full-forward unit
(sadi / iti / h3_sadi) in its ready list; while any is claimable the cap stays 1 per GPU, so their phase S is not starved.  Caps are
claims/cap_cast_gpu<g> (the strict one, as before) and claims/cap_cast_gpu<g>_<k>, taken under a mutex; a strict claim is refused
while ANY cap is held.  Usage: python patch_pool_f410.py <pool.py>"""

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


sub('def sadi_slot(u: tuple, claims: Path, gpu: str, take: bool) -> bool:',
    'def sadi_slot(u: tuple, claims: Path, gpu: str, take: bool, cast_relax: bool = False) -> bool:')

sub('''    method = f_split(u[2])[0]
    cap = claims / f"cap_{method}_gpu{gpu}" if method in METHOD_CAP else None
    if take:
        if cap is not None:
            try:
                os.mkdir(cap)
            except FileExistsError:
                ffx(u, claims, gpu, False, ff)
                return False
            (cap / "unit").write_text(unit_name(u))
''', '''    method = f_split(u[2])[0]
    caps = ([claims / f"cap_{method}_gpu{gpu}"] + [claims / f"cap_{method}_gpu{gpu}_{k}" for k in range(1, FF_SLOTS.get(gpu, 1))]
            if method in METHOD_CAP else [])
    cap = None
    if take:
        if caps:
            mutex = _ffx_mutex(claims, f"cap{gpu}")
            try:
                if sum(c.exists() for c in caps) >= (len(caps) if cast_relax else 1):
                    ffx(u, claims, gpu, False, ff)
                    return False
                cap = next(c for c in caps if not c.exists())
                try:
                    os.mkdir(cap)
                except FileExistsError:  # a pre-v4.10 worker took the strict cap meanwhile
                    ffx(u, claims, gpu, False, ff)
                    return False
                (cap / "unit").write_text(unit_name(u))
            finally:
                shutil.rmtree(mutex, ignore_errors=True)
''')

sub('''    if cap is not None:
        try:
            if (cap / "unit").read_text() == unit_name(u):
                shutil.rmtree(cap, ignore_errors=True)
        except FileNotFoundError:
            pass
''', '''    for c in caps:
        try:
            if (c / "unit").read_text() == unit_name(u):
                shutil.rmtree(c, ignore_errors=True)
        except FileNotFoundError:
            pass
''')

sub('''        unit = None
        for u in ready:
''', '''        unit = None
        relax = not any(is_ff(x) and f_split(x[2])[0] not in METHOD_CAP for x in ready)  # h-04 10:0x CAST cap relaxation
        for u in ready:
''')

sub('            if not sadi_slot(u, claims, gpu, take=True):\n',
    '            if not sadi_slot(u, claims, gpu, take=True, cast_relax=relax):\n')

path.write_text(text)
print("patched", path)

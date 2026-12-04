"""H3-C pool.py patch v3 on top of v2 (anchored; every anchor must match exactly once).  Usage: python patch_pool_h3s.py <pool.py>.
Per-GPU SADI slot (h-04, 11-17 18:4x): option F runs a full-prompt forward on SADI-active turns (peak 12.8 GB at 26.5k
tokens), so at most one h3_sadi unit runs per GPU at a time: claims/sadi_slot_gpu<g>/ (mkdir, holds the unit name),
taken together with the unit claim and released on every path that releases the claim.  Nothing else changes."""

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


sub('STRENGTH = {"sadi": 10.0, "iti": 10.0, "austeer": 20.0}  # middle of each validation grid\n',
    'def sadi_slot(u: tuple, claims: Path, gpu: str, take: bool) -> bool:\n'
    '    """One h3_sadi unit per GPU at a time (option F peaks at ~13 GB on long prompts).  take=True: acquire, False if\n'
    '    another SADI unit holds this GPU\'s slot; take=False: release if this unit holds it."""\n'
    '    if u[2] != "h3_sadi":\n'
    '        return True\n'
    '    slot = claims / f"sadi_slot_gpu{gpu}"\n'
    '    if take:\n'
    '        try:\n'
    '            os.mkdir(slot)\n'
    '        except FileExistsError:\n'
    '            return False\n'
    '        (slot / "unit").write_text(unit_name(u))\n'
    '        return True\n'
    '    try:\n'
    '        holder = (slot / "unit").read_text()\n'
    '    except FileNotFoundError:\n'
    '        return True\n'
    '    if holder == unit_name(u):\n'
    '        shutil.rmtree(slot, ignore_errors=True)\n'
    '    return True\n'
    '\n'
    '\n'
    'STRENGTH = {"sadi": 10.0, "iti": 10.0, "austeer": 20.0}  # middle of each validation grid\n')

sub('            if not h3_take(u, claims, gpu, uuid, args.worker):\n'
    '                shutil.rmtree(claims / unit_name(u), ignore_errors=True)\n'
    '                continue\n',
    '            if not h3_take(u, claims, gpu, uuid, args.worker):\n'
    '                shutil.rmtree(claims / unit_name(u), ignore_errors=True)\n'
    '                continue\n'
    '            if not sadi_slot(u, claims, gpu, take=True):\n'
    '                shutil.rmtree(claims / unit_name(u), ignore_errors=True)\n'
    '                continue\n')

sub('        if unit is None:\n            continue\n',
    '        if unit is None:\n            time.sleep(15)  # everything claimable is taken (e.g. this GPU\'s SADI slot is busy)\n            continue\n')

sub('        if not wait_for_partner(unit, claims, note):\n'
    '            shutil.rmtree(claims / unit_name(unit), ignore_errors=True)\n'
    '            continue\n'
    '        if not user_ready(unit, note):\n'
    '            shutil.rmtree(claims / unit_name(unit), ignore_errors=True)\n',
    '        if not wait_for_partner(unit, claims, note):\n'
    '            shutil.rmtree(claims / unit_name(unit), ignore_errors=True)\n'
    '            sadi_slot(unit, claims, gpu, take=False)\n'
    '            continue\n'
    '        if not user_ready(unit, note):\n'
    '            shutil.rmtree(claims / unit_name(unit), ignore_errors=True)\n'
    '            sadi_slot(unit, claims, gpu, take=False)\n')

sub('        shutil.rmtree(claims / unit_name(unit), ignore_errors=True)\n'
    '        note(f"{\'done\' if ok else \'FAILED\'}',
    '        shutil.rmtree(claims / unit_name(unit), ignore_errors=True)\n'
    '        sadi_slot(unit, claims, gpu, take=False)\n'
    '        note(f"{\'done\' if ok else \'FAILED\'}')

path.write_text(text)
print("patched", path)

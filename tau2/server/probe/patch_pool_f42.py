"""F-run pool v4.2 on top of v4.1 (anchored): full-forward exclusivity on the 24 GB A5000 (h-04 22:3x, rule (b)), so a
second GPU-2 worker (w6) can run without risking an OOM.  On a GPU in FF_EXCLUSIVE a full-forward unit (sadi/cast/iti,
option F, up to ~13 GB) starts only while no other unit of that GPU runs, and no unit starts while a full-forward unit runs
there; non-FF units (<= ~10 GB) may share the GPU.  Markers claims/ffx_gpu<g>/<unit> ('ff'|'non' + pid) are checked and
written under a per-GPU mutex (claims/ffx_mutex_gpu<g>, stale after 60 s); markers of dead processes are dropped.  The
check runs inside sadi_slot(), which every claim and every claim release already calls.  Other GPUs are unchanged.
Usage: python patch_pool_f42.py <pool.py>"""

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


sub('def sadi_slot(u: tuple, claims: Path, gpu: str, take: bool) -> bool:\n',
    'FF_EXCLUSIVE = ("2",)  # h-04 22:3x: on the 24 GB A5000 a full-forward unit runs alone (second worker w6)\n'
    '\n'
    '\n'
    'def _ffx_mutex(claims: Path, gpu: str) -> Path:\n'
    '    path = claims / f"ffx_mutex_gpu{gpu}"\n'
    '    for _ in range(600):\n'
    '        try:\n'
    '            os.mkdir(path)\n'
    '            return path\n'
    '        except FileExistsError:\n'
    '            try:\n'
    '                if time.time() - path.stat().st_mtime > 60:\n'
    '                    shutil.rmtree(path, ignore_errors=True)\n'
    '                    continue\n'
    '            except FileNotFoundError:\n'
    '                continue\n'
    '            time.sleep(0.1)\n'
    '    raise RuntimeError(f"ffx mutex {path} stayed busy")\n'
    '\n'
    '\n'
    'def _alive(pid: int) -> bool:\n'
    '    try:\n'
    '        os.kill(pid, 0)\n'
    '    except ProcessLookupError:\n'
    '        return False\n'
    '    except PermissionError:\n'
    '        return True\n'
    '    return True\n'
    '\n'
    '\n'
    'def ffx(u: tuple, claims: Path, gpu: str, take: bool, ff: bool) -> bool:\n'
    '    """Full-forward exclusivity on FF_EXCLUSIVE GPUs (see the module notes)."""\n'
    '    if gpu not in FF_EXCLUSIVE or not affine(u[2]):\n'
    '        return True\n'
    '    root = claims / f"ffx_gpu{gpu}"\n'
    '    root.mkdir(exist_ok=True)\n'
    '    mine = root / unit_name(u)\n'
    '    if not take:\n'
    '        mine.unlink(missing_ok=True)\n'
    '        return True\n'
    '    mutex = _ffx_mutex(claims, gpu)\n'
    '    try:\n'
    '        others = []\n'
    '        for marker in root.iterdir():\n'
    '            if marker == mine:\n'
    '                continue\n'
    '            try:\n'
    '                kind, pid = marker.read_text().split()\n'
    '            except (FileNotFoundError, ValueError):\n'
    '                continue\n'
    '            if not _alive(int(pid)):\n'
    '                marker.unlink(missing_ok=True)\n'
    '                continue\n'
    '            others.append(kind)\n'
    '        if (ff and others) or "ff" in others:\n'
    '            return False\n'
    '        mine.write_text(f"{\'ff\' if ff else \'non\'} {os.getpid()}")\n'
    '        return True\n'
    '    finally:\n'
    '        shutil.rmtree(mutex, ignore_errors=True)\n'
    '\n'
    '\n'
    'def sadi_slot(u: tuple, claims: Path, gpu: str, take: bool) -> bool:\n')

sub('''    unit holds."""
    if u[2] != "h3_sadi" and f_split(u[2])[0] not in F_FULL_FORWARD:
        return True
''', '''    unit holds.  On FF_EXCLUSIVE GPUs every unit also goes through ffx() (a full-forward unit runs alone there)."""
    ff = u[2] == "h3_sadi" or f_split(u[2])[0] in F_FULL_FORWARD
    if not take:
        ffx(u, claims, gpu, False, ff)
    elif not ffx(u, claims, gpu, True, ff):
        return False
    if not ff:
        return True
''')

sub('''            (slot / "unit").write_text(unit_name(u))
            return True
        return False
''', '''            (slot / "unit").write_text(unit_name(u))
            return True
        ffx(u, claims, gpu, False, ff)
        return False
''')

path.write_text(text)
print("patched", path)

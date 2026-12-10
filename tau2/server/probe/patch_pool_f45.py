"""F-run pool v4.5 on top of v4.4 (anchored).  h-04 AMENDMENT affinity scope (11-18 ~01:5x): always-on baselines unpinned
(no shared prefix with f_detect); f_detect/J5 stay pinned.
  - pinned(c): per-task GPU affinity only for conditions that are not one of the six F baselines (f_detect, h3_*, any future
    gated condition such as J5); f_caa/f_cast/f_mera/f_sadi/f_iti/f_austeer (grid + extensions) run on either GPU, take no
    task ownership and are not refused for another GPU's task.  GPU UUID per unit is still recorded (h3_runs).
  - task ownership (pinned units only) goes to the least-owned GPU: a GPU takes a new task only while it owns no more tasks
    than the other GPU (spreads phase-E f_detect/J5 load evenly).
  - claim order per GPU (gpu_order): GPU 5 tries full-forward units (sadi/cast/iti) first, within its 2 FF slots and the
    1-CAST cap, then non-FF; GPU 2 keeps v4.4's non-FF first (an FF unit runs exclusively there only when no non-FF unit is
    claimable).
  - the FF slot / exclusivity check now runs before the ownership take (a claim refused by a busy slot no longer takes
    ownership of the task).
Usage: python patch_pool_f45.py <pool.py>"""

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


sub('def affine(cond: str) -> bool:\n    return cond in H3 or cond.startswith("f_")\n',
    'def affine(cond: str) -> bool:\n    return cond in H3 or cond.startswith("f_")\n'
    '\n\n'
    'UNPINNED = tuple(F_ART)  # h-04 AMENDMENT affinity scope: always-on baselines may run on either GPU\n'
    '\n\n'
    'def pinned(cond: str) -> bool:\n'
    '    """Per-task GPU affinity applies (f_detect, h3_*, gated conditions such as J5); False for the six F baselines."""\n'
    '    return affine(cond) and f_split(cond)[0] not in UNPINNED\n')

sub('''    """h3 units of tasks this GPU owns first (queue order), then everything else; another GPU's tasks are dropped."""
    keyed = []
    for u in ready:
        if affine(u[2]) and (claims / f"gpu_{u[0]}_{u[1]}.json").exists():
            owner = h3_owner(u[0], u[1], claims)
            if owner is None or owner.get("gpu") != gpu:
                continue
            keyed.append((0, u))
        else:
            keyed.append((1, u))
''', '''    """Pinned units of tasks this GPU owns and unpinned F baselines of any task first (queue order), then pinned units of
    unowned tasks and non-affine units; pinned units of another GPU's tasks are dropped."""
    keyed = []
    for u in ready:
        pin = pinned(u[2])
        if pin and (claims / f"gpu_{u[0]}_{u[1]}.json").exists():
            owner = h3_owner(u[0], u[1], claims)
            if owner is None or owner.get("gpu") != gpu:
                continue
            keyed.append((0, u))
        else:
            keyed.append((1 if pin or not affine(u[2]) else 0, u))
''')

sub('''    complete, so the first GPU wins atomically)."""
    if not affine(u[2]):
        return True
    path = claims / f"gpu_{u[0]}_{u[1]}.json"
    if not path.exists():
''', '''    complete, so the first GPU wins atomically).  Unpinned units: always True, no ownership.  A new task is taken only
    while this GPU owns no more tasks than every other GPU (least-owned)."""
    if not pinned(u[2]):
        return True
    path = claims / f"gpu_{u[0]}_{u[1]}.json"
    if not path.exists():
        counts = owned_counts(claims)
        if counts.get(gpu, 0) > min(v for g, v in counts.items() if g != gpu):
            return False
''')

sub('def h3_take(u: tuple, claims: Path, gpu: str, uuid: str, worker: str) -> bool:',
    'def owned_counts(claims: Path) -> dict:\n'
    '    counts = {g: 0 for g in GPUS}\n'
    '    for p in claims.glob("gpu_*.json"):\n'
    '        try:\n'
    '            g = json.loads(p.read_text()).get("gpu")\n'
    '        except (FileNotFoundError, json.JSONDecodeError):\n'
    '            continue\n'
    '        if g in counts:\n'
    '            counts[g] += 1\n'
    '    return counts\n'
    '\n\n'
    'def h3_take(u: tuple, claims: Path, gpu: str, uuid: str, worker: str) -> bool:')

sub('''def ff_last(ready: list, gpu: str) -> list:
    """h-04 01:29: on FF_EXCLUSIVE GPUs non-full-forward units are claimed first (stable; affinity unchanged)."""
    if gpu not in FF_EXCLUSIVE:
        return ready
    return [u for u in ready if not is_ff(u)] + [u for u in ready if is_ff(u)]
''', '''FF_FIRST = ("5",)  # h-04 AMENDMENT affinity scope: GPU 5 drains full-forward units (any task) first


def gpu_order(ready: list, gpu: str) -> list:
    """FF_EXCLUSIVE GPUs claim non-full-forward units first (h-04 01:29), FF_FIRST GPUs full-forward units first; stable."""
    ff = [u for u in ready if is_ff(u)]
    non = [u for u in ready if not is_ff(u)]
    if gpu in FF_EXCLUSIVE:
        return non + ff
    if gpu in FF_FIRST:
        return ff + non
    return ready
''')

sub('        ready = ff_last(h3_order([u for u in todo if states[u] == "ready"], claims, gpu), gpu)\n',
    '        ready = gpu_order(h3_order([u for u in todo if states[u] == "ready"], claims, gpu), gpu)\n')

sub('''            if not h3_take(u, claims, gpu, uuid, args.worker):
                shutil.rmtree(claims / unit_name(u), ignore_errors=True)
                continue
            if not sadi_slot(u, claims, gpu, take=True):
                shutil.rmtree(claims / unit_name(u), ignore_errors=True)
                continue
''', '''            if not sadi_slot(u, claims, gpu, take=True):
                shutil.rmtree(claims / unit_name(u), ignore_errors=True)
                continue
            if not h3_take(u, claims, gpu, uuid, args.worker):
                sadi_slot(u, claims, gpu, take=False)
                shutil.rmtree(claims / unit_name(u), ignore_errors=True)
                continue
''')

path.write_text(text)
print("patched", path)

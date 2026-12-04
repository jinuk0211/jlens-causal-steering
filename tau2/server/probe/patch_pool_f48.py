"""F-run pool v4.8 on top of v4.7 (anchored; scheduling only, no decision change, h-04 11-18 ~08:5x "per-method selection and
phase-E append"): phase S units (airline TRAIN tasks of the manifest) are claimed before phase E units (airline held-out +
retail) on every GPU; inside each phase the v4.6 order holds (GPU 5: cast FF, other FF, non-FF; GPU 2: non-FF, cast FF,
other FF; h3_order's pinned-owner rules).  Usage: python patch_pool_f48.py <pool.py>"""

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


sub('FF_FIRST = ("5",)', '''PHASE_S_TASKS = frozenset(json.loads(F_MANIFEST.read_text())["splits"]["train_task_ids"])


def phase_rank(u: tuple) -> int:
    """0 = F-run phase S (airline TRAIN), 1 = everything else (phase E); h-04 08:5x: phase S keeps priority."""
    return 0 if u[0] == "airline" and u[1] in PHASE_S_TASKS else 1


FF_FIRST = ("5",)''')

sub('        ready = gpu_order(h3_order([u for u in todo if states[u] == "ready"], claims, gpu), gpu)\n',
    '        ready = sorted(gpu_order(h3_order([u for u in todo if states[u] == "ready"], claims, gpu), gpu), key=phase_rank)\n')

path.write_text(text)
print("patched", path)

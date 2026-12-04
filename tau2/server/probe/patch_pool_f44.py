"""F-run pool v4.4 on top of v4.3 (anchored; scheduling only, no decision change, h-04 01:29): on FF_EXCLUSIVE GPUs (GPU 2)
a worker tries every claimable non-full-forward unit before any full-forward unit (sadi/cast/iti), so an FF unit starts
there only when no non-FF GPU-2 unit is claimable.  The order inside each group is h3_order's (owned tasks first, queue
order); per-task GPU affinity is unchanged.  Usage: python patch_pool_f44.py <pool.py>"""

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
    'def is_ff(u: tuple) -> bool:\n'
    '    return u[2] == "h3_sadi" or f_split(u[2])[0] in F_FULL_FORWARD\n'
    '\n'
    '\n'
    'def ff_last(ready: list, gpu: str) -> list:\n'
    '    """h-04 01:29: on FF_EXCLUSIVE GPUs non-full-forward units are claimed first (stable; affinity unchanged)."""\n'
    '    if gpu not in FF_EXCLUSIVE:\n'
    '        return ready\n'
    '    return [u for u in ready if not is_ff(u)] + [u for u in ready if is_ff(u)]\n'
    '\n'
    '\n'
    'def sadi_slot(u: tuple, claims: Path, gpu: str, take: bool) -> bool:')

sub('        ready = h3_order([u for u in todo if states[u] == "ready"], claims, gpu)\n',
    '        ready = ff_last(h3_order([u for u in todo if states[u] == "ready"], claims, gpu), gpu)\n')

path.write_text(text)
print("patched", path)

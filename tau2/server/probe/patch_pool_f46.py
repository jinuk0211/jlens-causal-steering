"""F-run pool v4.6 on top of v4.5 (anchored; scheduling only, no decision change, h-04 11-18 ~04:1x): inside the full-forward
group of gpu_order() the f_cast units come first (FF_METHOD_FIRST), so a worker taking an FF unit takes a CAST unit whenever
the 1-CAST-per-GPU cap is free and otherwise sadi/iti as before (a refused CAST claim falls through to the next unit).  Goal:
the cast_s0.5 R3 verdict (and cast_s0.25 if triggered) early instead of serially at the queue tail.  Applies to both GPUs:
GPU 5 = [cast FF, other FF, non-FF], GPU 2 = [non-FF, cast FF, other FF].  Usage: python patch_pool_f46.py <pool.py>"""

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


sub('''def gpu_order(ready: list, gpu: str) -> list:
    """FF_EXCLUSIVE GPUs claim non-full-forward units first (h-04 01:29), FF_FIRST GPUs full-forward units first; stable."""
    ff = [u for u in ready if is_ff(u)]
''', '''FF_METHOD_FIRST = ("cast",)  # h-04 04:1x: CAST units lead the FF group (capped at 1 per GPU; R3 verdict early)


def gpu_order(ready: list, gpu: str) -> list:
    """FF_EXCLUSIVE GPUs claim non-full-forward units first (h-04 01:29), FF_FIRST GPUs full-forward units first; inside
    the FF group FF_METHOD_FIRST units come first (h-04 04:1x); stable."""
    ff = [u for u in ready if is_ff(u)]
    ff = [u for u in ff if f_split(u[2])[0] in FF_METHOD_FIRST] + [u for u in ff if f_split(u[2])[0] not in FF_METHOD_FIRST]
''')

path.write_text(text)
print("patched", path)

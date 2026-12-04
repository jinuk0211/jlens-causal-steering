"""F-run pool v4.9 on top of v4.8 (anchored; h-04 11-18 09:5x AMENDMENT grid-edge extension): the strong-edge extension rungs
(2x and 4x the strongest grid strength; not MERA) map to the Haiku user like every F condition, so a worker can run them with
the same settings; each worker's registry entry (claims/procs_gpu<g>/<worker>) carries "caps=edge_strong" so f_select appends a
strong-edge rung only when every live worker runs a pool that knows it.  Weak-edge rungs are the existing F_EXT names (already
mapped).  No scheduling change.  Usage: python patch_pool_f49.py <pool.py>"""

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


sub('USER_LLM.update({f_name(m, s): HAIKU_USER for m, v in F_EXT.items() for s in v})  # R3 low-edge extensions\n',
    'USER_LLM.update({f_name(m, s): HAIKU_USER for m, v in F_EXT.items() for s in v})  # R3 low-edge extensions\n'
    'F_EDGE_STRONG = {m: (2 * max(F_SPEC[m]["strengths"]), 4 * max(F_SPEC[m]["strengths"])) for m in F_ART if m != "mera"}\n'
    'USER_LLM.update({f_name(m, s): HAIKU_USER for m, v in F_EDGE_STRONG.items() for s in v})  # grid-edge extension, strong side\n')

sub(r'''        (root / worker).write_text(f"{os.getpid()}\n")''',
    r'''        (root / worker).write_text(f"{os.getpid()} caps=edge_strong\n")''')

path.write_text(text)
print("patched", path)

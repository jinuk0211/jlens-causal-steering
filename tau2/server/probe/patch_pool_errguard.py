"""Add the errguard condition (EXPLORATORY, artifacts/errguard_prereg.json) to a D7s-patched pilot pool.py.

errguard_s<k>: jlens_rewrite, mode gate, rewrite_gate after_error, style note (the D7c note), no steering;
same spec (write prefixes, rank telemetry), user T = 0.7 and tau2 --seed <k> as d7obs_s<k>.
Usage: patch_pool_errguard.py <pool.py> [<out.py>]
"""

import sys
from pathlib import Path

src = Path(sys.argv[1])
dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src
s = src.read_text(encoding="utf-8").replace("\r\n", "\n")
if '"errguard"' in s:
    raise SystemExit(f"{src} already has errguard")


def sub(old: str, new: str) -> None:
    global s
    if s.count(old) != 1:
        raise SystemExit(f"anchor not found exactly once: {old!r}")
    s = s.replace(old, new)


sub('D7S = {"d7obs": "observe", "d7c10": "gate"}\n',
    '# errguard (EXPLORATORY): note regeneration of write turns that directly follow a tool "Error", no rank condition\n'
    'D7S = {"d7obs": "observe", "d7c10": "gate", "errguard": "gate"}\n')
sub('        if base == "d7c10":\n'
    '            out.update(rewrite_style="note", rewrite_note=d7s_note())\n',
    '        if base in ("d7c10", "errguard"):\n'
    '            out.update(rewrite_style="note", rewrite_note=d7s_note())\n'
    '        if base == "errguard":\n'
    '            out["rewrite_gate"] = "after_error"\n')
dst.write_text(s, encoding="utf-8")
print(f"patched {src} -> {dst}")

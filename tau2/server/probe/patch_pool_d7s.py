"""Add the D7s stress-set conditions (EXPLORATORY, artifacts/d7s_prereg.json) to a pilot pool.py.

cond = <base>_s<seed>, one episode per unit, tau2 --seed <seed>, user T = 0.7, no detect dependency:
  d7obs_s<k>  jlens_rewrite mode observe: gate R*=10 scored on every turn, telemetry only
  d7c10_s<k>  jlens_rewrite mode gate, style note: a fired write turn is regenerated with
              '[system note] ' + the D7c note appended as a user turn (no steering)
Usage: patch_pool_d7s.py <pool.py> [<out.py>]
"""

import sys
from pathlib import Path

src = Path(sys.argv[1])
dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src
s = src.read_text(encoding="utf-8").replace("\r\n", "\n")
if "D7S = {" in s:
    raise SystemExit(f"{src} already has the D7s conditions")


def sub(old: str, new: str) -> None:
    global s
    if s.count(old) != 1:
        raise SystemExit(f"anchor not found exactly once: {old!r}")
    s = s.replace(old, new)


sub('BASELINES = ("caa", "sadi", "iti", "austeer")\n',
    'BASELINES = ("caa", "sadi", "iti", "austeer")\n'
    '# D7s stress set (EXPLORATORY: gate R*=10 chosen after looking at the data); cond = <base>_s<seed>\n'
    'D7S = {"d7obs": "observe", "d7c10": "gate"}\n'
    'D7S_SPEC = ART / "d7_rewrite_r10_exploratory.json"\n'
    '\n\n'
    'def d7s_split(cond: str) -> tuple:\n'
    '    base, _, seed = cond.rpartition("_s")\n'
    '    return (base, int(seed)) if base in D7S and seed.isdigit() else (None, None)\n'
    '\n\n'
    'def d7s_note() -> str:\n'
    '    return "[system note] " + json.loads((ART / "d7c_prereg.json").read_text())["note_text"]\n')
sub('def intervention(cond: str) -> dict:\n',
    'def intervention(cond: str) -> dict:\n'
    '    base, _seed = d7s_split(cond)\n'
    '    if base is not None:\n'
    '        out = {"kind": "steer", "method": "jlens_rewrite", "layer": 20, "strength": 0.0,\n'
    '               "rewrite_spec_path": str(D7S_SPEC), "rewrite_mode": D7S[base]}\n'
    '        if base == "d7c10":\n'
    '            out.update(rewrite_style="note", rewrite_note=d7s_note())\n'
    '        return out\n')
sub('    user_args = {"temperature": 0.7} if cond == "fitx" else {}\n',
    '    user_args = {"temperature": 0.7} if cond == "fitx" or d7s_split(cond)[0] else {}\n')
sub('        "--seed", "300",\n', '        "--seed", str(d7s_split(cond)[1] or 300),\n')
sub('    if c not in ("detect", "fitx"):\n',
    '    if d7s_split(c)[0] is not None:\n'
    '        return "ready" if D7S_SPEC.exists() else "blocked"\n'
    '    if c not in ("detect", "fitx"):\n')
dst.write_text(s, encoding="utf-8")
print(f"patched {src} -> {dst}")

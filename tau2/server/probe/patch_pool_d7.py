"""Add the D7 conditions to a pilot pool.py (in place or to another path).

d7gate         pre-registered gate, R* = 80 (artifacts/d7_rewrite.json)
d7always       control: every write turn regenerated (same spec, mode always)
d7gate10_expl  EXPLORATORY gate, R* = 10 chosen after looking at the data
               (artifacts/d7_rewrite_r10_exploratory.json)
All three: method jlens_rewrite at L20; strength and decode-token limit from the pre-run amendment
artifacts/d7_amendment.json "chosen" (units stay blocked while it is unset); 2 trials, user T = 0.7
(paired with fitx); no dependency on the detect episode.
Usage: patch_pool_d7.py <pool.py> [<out.py>]
"""

import sys
from pathlib import Path

src = Path(sys.argv[1])
dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src
s = src.read_text(encoding="utf-8").replace("\r\n", "\n")
if "D7 = {" in s:
    raise SystemExit(f"{src} already has the D7 conditions")


def sub(old: str, new: str) -> None:
    global s
    if s.count(old) != 1:
        raise SystemExit(f"anchor not found exactly once: {old!r}")
    s = s.replace(old, new)


sub('BASELINES = ("caa", "sadi", "iti", "austeer")\n',
    'BASELINES = ("caa", "sadi", "iti", "austeer")\n'
    '# D7 two-pass refusal-rank rewrite (jlens_rewrite): condition -> (mode, spec); d7gate10_expl is EXPLORATORY\n'
    'D7 = {"d7gate": ("gate", "d7_rewrite.json"), "d7always": ("always", "d7_rewrite.json"),\n'
    '      "d7gate10_expl": ("gate", "d7_rewrite_r10_exploratory.json")}\n')
sub('def intervention(cond: str) -> dict:\n',
    'def d7_chosen() -> dict | None:\n'
    '    path = ART / "d7_amendment.json"  # pre-run amendment: strength / decode-token limit picked by its rule\n'
    '    return json.loads(path.read_text()).get("chosen") if path.exists() else None\n'
    '\n\n'
    'def intervention(cond: str) -> dict:\n'
    '    if cond in D7:\n'
    '        chosen = d7_chosen()\n'
    '        out = {"kind": "steer", "method": "jlens_rewrite", "layer": 20, "strength": float(chosen["alpha"]),\n'
    '               "rewrite_spec_path": str(ART / D7[cond][1]), "rewrite_mode": D7[cond][0]}\n'
    '        if chosen.get("decode_tokens") is not None:\n'
    '            out["rewrite_decode_tokens"] = int(chosen["decode_tokens"])\n'
    '        return out\n')
sub('    return 2 if cond == "fitx" else 1\n', '    return 2 if cond in ("fitx", *D7) else 1\n')
sub('    user_args = {"temperature": 0.7} if cond == "fitx" else {}\n',
    '    user_args = {"temperature": 0.7} if cond in ("fitx", *D7) else {}\n')
sub('    if c not in ("detect", "fitx"):\n',
    '    if c in D7 and (not (ART / D7[c][1]).exists() or d7_chosen() is None):\n'
    '        return "blocked"\n'
    '    if c not in ("detect", "fitx", *D7):\n')
dst.write_text(s, encoding="utf-8")
print(f"patched {src} -> {dst}")

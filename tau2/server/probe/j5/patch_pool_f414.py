"""F-run pool v4.14 on top of v4.13 (anchored; h-04 11-19 02:5x GO J5): condition f_j5 = jlens_j5 (tau2.agent.j5) with
artifacts/j5_spec.json; Haiku user; pinned to the task's owner GPU automatically (not one of the six baselines); non-FF.
Usage: python patch_pool_f414.py <pool.py>"""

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
    'F_J5 = "f_j5"  # J5: refusal-mass gate + J-Servo native-margin veto (probe/j5; h-04 11-19 GO J5)\n'
    'J5_SPEC = ART / "j5_spec.json"\n'
    'USER_LLM[F_J5] = HAIKU_USER\n')

sub('def intervention(cond: str) -> dict:\n    if cond in H3:',
    'def intervention(cond: str) -> dict:\n'
    '    if cond == F_J5:\n'
    '        return {"kind": "steer", "method": "jlens_j5", "layer": 20, "strength": 0.0, "j5_spec_path": str(J5_SPEC)}\n'
    '    if cond in H3:')

sub('    if c == "f_detect":\n        return "ready"\n',
    '    if c == "f_detect":\n        return "ready"\n'
    '    if c == F_J5:\n        return "ready" if J5_SPEC.exists() else "blocked"\n')

path.write_text(text)
print("patched", path)

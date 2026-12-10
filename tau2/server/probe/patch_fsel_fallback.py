import sys
from pathlib import Path
p = Path(sys.argv[1]); s = p.read_text()
old = '            rec["fallback"] = "no eligible strength (all degenerate / skipped, R4)"\n'
new = '''            ran = [c for c in conds if any(rewards.get((d, t, c)) is not None for d, t in tasks)]
            nr = [c for c in conds if c not in ran]
            st = lambda cs: ", ".join("s" + c.rpartition("_s")[2] for c in cs)  # noqa: E731
            rec["fallback"] = (f"{m.upper()}: no non-degenerate strength on this agent ({st(list(reversed(ran)))} all \u2265 50% degenerate"
                               + (f"; {st(nr)} not run" if nr else "") + ")")  # h-04 10:4x wording; R4: no phase-E arm
'''
assert s.count(old) == 1, s.count(old)
p.write_text(s.replace(old, new)); print("patched", p)

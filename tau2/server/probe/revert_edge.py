"""Build the grid-edge-withdrawn f_dose.py / f_select.py from their .pre_edge versions (h-04 11-18 10:0x): f_dose keeps only the
narrowed R3 guard of the skip (r3_base) + the F_POOL_DIR test hook; f_select gets the descriptive grid-edge note, the
'amendment withdrawn' ineligible label and a no-op --fdose.  Usage: python revert_edge.py <probe dir> <out dir>"""
import sys
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])


def sub(text, old, new):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"anchor matched {n} times: {old[:80]!r}")
    return text.replace(old, new)


d = (src / "f_dose.py.pre_edge").read_text()
d = sub(d, "import json\nimport sys\n", "import json\nimport os\nimport sys\n")
d = sub(d, 'sys.path.insert(0, str(R / "pilot"))', 'sys.path.insert(0, os.environ.get("F_POOL_DIR", str(R / "pilot")))  # tests may point at a staged pool')
d = sub(d, "def reward(prefix, d, t, c):", '''def r3_triggered(b):
    return b["degenerate"] >= R3_DETERMINED or (b["complete"] and b["frac"] is not None and b["frac"] >= 0.2)


def r3_base(m, x, steps, rows, queued, train):
    """True if rung x is on the live R3 chain (every earlier step triggered R3) and its next lower step is not queued yet, so
    its own R3 verdict can still add an extension."""
    for i, s in enumerate(steps[:-1]):
        if s == x:
            return ("airline", train[0], pool.f_name(m, steps[i + 1])) not in queued
        b = rows.get(pool.f_name(m, s))
        if b is None or not r3_triggered(b):
            return False
    return False


def reward(prefix, d, t, c):''')
d = sub(d, '''            if (x in steps[:-1] and ("airline", train[0], pool.f_name(m, steps[steps.index(x) + 1])) not in queued
                    and not''', '''            if (r3_base(m, x, steps, rows, queued, train)
                    and not''')
(out / "f_dose.py").write_text(d)

s = (src / "f_select.py.pre_edge").read_text()
s = sub(s, '''        if skips and all("selection determined" in s for s in skips):''', '''        if skips and all("amendment withdrawn" in s for s in skips):
            out[c] = "withdrawn: grid-edge extension amendment withdrawn (h-04 11-18 10:0x); not used for selection"
            continue
        if skips and all("selection determined" in s for s in skips):''')
s = sub(s, '''                rec["notes"].append(f"{c}: CAP rate {k}/{n} >= 2x f_detect ({kd}/{nd}): dose effect, reported")
''', '''                rec["notes"].append(f"{c}: CAP rate {k}/{n} >= 2x f_detect ({kd}/{nd}): dose effect, reported")
        if rec.get("grid_edge") and rec["chosen"]:
            side = "weak" if rec["chosen"] == next(iter(rec["by_condition"])) else "strong"
            rec["notes"].append(f"[GRID EDGE] selected at the {side} edge of the tested range; reported, not extended")
''')
s = sub(s, '''    ap.add_argument("--changes", default=str(R / "reserve/changes.md"))''', '''    ap.add_argument("--changes", default=str(R / "reserve/changes.md"))
    ap.add_argument("--fdose", default=str(R / "artifacts/f_dose"), help="unused since the grid-edge withdrawal (tests pass it)")''')
(out / "f_select.py").write_text(s)
print("built", out)

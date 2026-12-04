"""F-run pool v4.1 on top of v4 (anchored): MERA's pre-registered R3 low-dose extension (h-04 21:1x: alpha 0.70, then 0.72,
both below 0.731 where it never fires) joins F_EXT, so those condition names get the Haiku user and no max_time like every
other F condition.  Nothing else changes.  Usage: python patch_pool_f41.py <pool.py>"""

import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text()
old = 'F_EXT = {m: (0.5 * min(F_SPEC[m]["strengths"]), 0.25 * min(F_SPEC[m]["strengths"])) for m in F_ART if m != "mera"}\n'
new = old + 'F_EXT["mera"] = (0.70, 0.72)  # h-04 21:1x: MERA low-dose extension (alpha toward 0.731, where it never fires)\n'
if text.count(old) != 1:
    raise SystemExit(f"anchor matched {text.count(old)} times")
path.write_text(text.replace(old, new))
print("patched", path)

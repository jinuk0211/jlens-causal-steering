"""E4B PB (user 12-03 20:0x), after pbg_patch.py, in a work directory (argv[1]):
- ab_pb VIO_VARIANTS["s0nm64g"]: E18 (s0nm64) with the band L8-31 of 32 layers scaled to 42 as G4AM scaled its band (floor): L10-40;
  stems, AUROC pick (high), 64 neurons, dose -0.0707 x resnorm / ||w||, site prename, op shift unchanged.
- ab_core platform "pbg": bf16 on project-b GPUs 1, 2 (A5000, allowed by the user 12-03) and 5, only when the GPU has no other process."""
import sys
from pathlib import Path

W = Path(sys.argv[1])


def sub(name, old, new, count=1):
    p = W / name
    s = p.read_text(encoding="utf-8")
    n = s.count(old)
    if n != count:
        raise SystemExit(f"{name}: expected {count} of {old!r}, found {n}")
    p.write_text(s.replace(old, new), encoding="utf-8")
    print(f"{name}: patched {old[:60]!r}")


sub("ab_pb.py", "1.41 x E17's coherent push\"}}",
    "1.41 x E17's coherent push\"},\n"
    "                \"s0nm64g\": {\"stems\": NAME_STEMS, \"l0\": 10, \"l1\": 40, \"pick\": \"high\", \"dose\": -0.0707, \"k\": 64,\n"
    "                            \"note\": \"E18 on Gemma-4-E4B (user 12-03 20:0x): L8-31 of 32 layers scaled to 42 as G4AM (floor), L10-40; else as s0nm64\"}}")
sub("ab_core.py", 'elif plat in ("r3090", "a4000", "t2080", "g12"):', 'elif plat in ("r3090", "a4000", "t2080", "g12", "pbg"):')
sub("ab_core.py", '"g12": ("3", "4", "5")}[plat]', '"g12": ("3", "4", "5"), "pbg": ("1", "2", "5")}[plat]')

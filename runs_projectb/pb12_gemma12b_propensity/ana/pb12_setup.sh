#!/bin/bash
# pb12/ana from pbg/ana (E4B PB code, Gemma radd path) for Gemma-4-12B-it on GPUs 4 and 5 (user 12-04 13:0x).
set -e
B=/home/project-b/LJW/agentbench2
W=$B/pb12/ana
cd $W
for f in ab_core.py ab_pb.py pb_common.py pb_lib.sh pb_replay.py pb_run.py pb_serve_v4.py; do
  [ -e $f ] || cp $B/pbg/ana/$f .
done
[ -e pb/tasks.json ] || cp $B/pbg/ana/pb/tasks.json pb/
[ -e pb/scen ] || ln -s $B/ana/pb/scen pb/scen
[ -e pb/data ] || ln -s $B/ana/pb/data pb/data
cp -n $B/g12/ana/ne12/g12_resnorm.npy search/am/
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
$HPY - <<'P'
import numpy as np
from pathlib import Path
out = Path("search/am/refstats.npz")
if not out.exists():
    rn = np.load("search/am/g12_resnorm.npy")
    assert rn.shape == (48,), rn.shape
    np.savez(out, resnorm=rn)
print("refstats", np.load(out)["resnorm"].shape)

p = Path("ab_core.py")
s = p.read_text(encoding="utf-8")
if '"pb12"' not in s:
    a = 'elif plat in ("r3090", "a4000", "t2080", "g12", "pbg"):'
    b = '"pbg": ("1", "2", "5")}[plat]'
    assert s.count(a) == 1 and s.count(b) == 1
    s = s.replace(a, 'elif plat in ("r3090", "a4000", "t2080", "g12", "pbg", "pb12"):')
    s = s.replace(b, '"pbg": ("1", "2", "5"), "pb12": ("4", "5")}[plat]')
    p.write_text(s, encoding="utf-8")
print("ab_core pb12:", '"pb12": ("4", "5")' in p.read_text(encoding="utf-8"))

p = Path("ab_pb.py")
s = p.read_text(encoding="utf-8")
if '"s0nm64t"' not in s:
    a = '"note": "E18 on Gemma-4-E4B (user 12-03 20:0x): L8-31 of 32 layers scaled to 42 as G4AM (floor), L10-40; else as s0nm64"}'
    assert s.count(a) == 1
    s = s.replace(a, a + ',\n                "s0nm64t": {"stems": NAME_STEMS, "l0": 12, "l1": 46, "pick": "high", "dose": -0.0707, "k": 64,\n'
                  '                            "note": "E18 on Gemma-4-12B-it (user 12-04 13:0x): L8-31 of 32 layers scaled to 48 (floor) = L12-46; J-lens = own 12B lens '
                  '(L12-36, g12) + the same recipe fit on L37-46 (pb12_fit.py); else as s0nm64"}')
    p.write_text(s, encoding="utf-8")
print("ab_pb s0nm64t:", '"s0nm64t"' in p.read_text(encoding="utf-8"))
P
grep -n "AB_FORBIDDEN_GPUS" pb_lib.sh
ls -la $W $W/pb $W/search/am

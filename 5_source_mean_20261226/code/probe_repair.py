"""One check of repair on the real model: an older finished path goes on at its stuck layer, in a folder of its own. python probe_repair.py ad_M_0"""
import os, shutil, sys
from pathlib import Path
os.environ["PRUNE_DIR"] = "prune_probe"
import torch
import cptn_prune as Q
name = sys.argv.pop(1)
assert Q.D.name == "prune_probe"
P = Path("/home/project-b/LJW/cptn_1224/prune")
for d in ("search", "fine", "part", "tidy"):
    (Q.D / d).mkdir(parents=True, exist_ok=True)
shutil.copy(P / "items.json", Q.D / "items.json")
shutil.copy(P / f"search/{name}_R.pt", Q.D / f"search/{name}_R.pt")
shutil.copy(P / f"fine_v3/{name}.pt", Q.D / f"fine/{name}.pt")
import cptn_cut
cptn_cut.cut(name)
b, c, h = name.split("_")
Q.fine(b, c, int(h))
(Q.D / "repair.done").write_text("ok")

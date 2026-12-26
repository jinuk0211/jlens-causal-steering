"""One check on the real model: layers 1 and 0 of ad_M_1 again, from the finished path of the layers above. PRUNE_DIR = prune_try"""
import os, shutil, sys
from pathlib import Path
os.environ["PRUNE_DIR"] = "prune_probe"
import torch
import cptn_prune as Q
D, P = Q.D, Path(Q.D).parent / "prune"
(D / "search").mkdir(parents=True, exist_ok=True)
shutil.copy(P / "items.json", D / "items.json")
X, S = torch.load(P / "fine/ad_M_1.pt"), torch.load(P / "search/ad_M_1_R.pt")
k = torch.zeros(295808, dtype=torch.bool)
k[X["keep"]] = True
s = torch.zeros_like(k)
s[S["keep"]] = True
for l in (0, 1):
    a = l * 9216 + sum(16 if i % 4 == 3 else 32 for i in range(l))
    k[a:a + 9216] = s[a:a + 9216]
S["keep"], S["hist"] = k.nonzero()[:, 0], [h for h in S["hist"] if h["l"] in (0, 1)]
Q.save(S, D / "search/ad_M_1_R.pt")
Q.fine("ad", "M", 1)

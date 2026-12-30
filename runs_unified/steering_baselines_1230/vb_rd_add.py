import json
import sys

import numpy as np
import torch

import vb_rd as R

m = sys.argv[1]
W = R.Z / "rd" / f"{m}_first"
rows = json.loads((W / "direction_evaluations.json").read_text(encoding="utf-8"))
assert json.loads((W / "direction_evaluations_filtered.json").read_text(encoding="utf-8")) == []
d = torch.load(W / "mean_diffs.pt", map_location="cpu").float().cpu().numpy()
assert np.isfinite(d).all() and len(rows) == d.shape[0] * d.shape[1], (d.shape, len(rows))
ok = [x for x in rows if x["layer"] < int(d.shape[1] * 0.8)]
best = sorted(ok, key=lambda x: -x["steering_score"])
pos, layer = best[0]["position"], best[0]["layer"]
ref = np.full(d.shape[1:], np.nan, np.float32)
ref[:-1] = d[pos, 1:]
out = R.Z / f"cap/rd_{m}.npz"
assert not out.exists()
np.savez(out, dirs=d.astype(np.float32), pos=pos, layer=layer, raw=d[pos, layer], refusal=ref, kept=sys.argv[2], rule="highest score when added")
u = lambda a: a / np.linalg.norm(a)
print(m, "chosen position", pos, "layer", layer, "norm", round(float(np.linalg.norm(d[pos, layer])), 2), "score when added", [round(x["steering_score"], 2) for x in best[:5]],
      "same layer, cosine to the other positions", [round(float(u(d[p, layer]) @ u(d[pos, layer])), 2) for p in range(-d.shape[0], 0)])

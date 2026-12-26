"""dense.pt -> dense_net.json (nodes, words, flows of all pairs, confirmed links) for the figure. Usage: python dense_export.py DIR"""
import json, sys
from pathlib import Path
import torch
import cptn_dense as D
d = Path(sys.argv[1])
R = torch.load(d / "dense.pt", weights_only=False)
V, O = D.analyse(R)
word = {a: (b, c) for a, b, c in R.get("words", [])}
out = {"nodes": [{"n": D.nm(c), "c": list(c), "w": word.get(D.nm(c), ([], False))[0], "pool": word.get(D.nm(c), ([], False))[1]} for c in V], "fams": D.FAMS, "states": {}}
for s, o in O.items():
    F = o["F"][:, :len(V)].mean(0)
    pos = (o["F"][:, :len(V)] > 0).float().mean(0)
    out["states"][s] = {"n": o["n"], "eff": [round(float(x), 5) for x in o["eff"]], "words": [[round(float(x), 5) for x in r] for r in o["words"]],
                        "links": [{k: (D.nm(x[k]) if k in "uv" else round(x[k], 5) if isinstance(x[k], float) else x[k]) for k in ("u", "v", "flow", "share", "reset", "rand", "p", "q", "ok")} for x in o["links"]],
                        "flow": [[int(v), int(u), round(float(F[v, u]), 5), round(float(pos[v, u]), 2)] for v, u in torch.nonzero(F.abs() > 1e-4).tolist()]}
json.dump(out, open(d / "dense_net.json", "w", encoding="utf-8"), ensure_ascii=False)
print("exported", len(V), {s: (len(o["links"]), sum(x["ok"] for x in o["links"])) for s, o in O.items()})

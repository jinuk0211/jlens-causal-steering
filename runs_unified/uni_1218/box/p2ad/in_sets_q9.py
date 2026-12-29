"""UNI P2 AD instruction push, Q9 set selection (registered 2026-12-19 2x KST, PROTOCOL "P2-AD Q9"). Local CPU, numpy only.
Pool (eq:pool, both ends): a neuron joins with sign s when its readout end R^s (top 10 of the Q9 J-lens TSV, promotes = +1, suppresses = -1)
has >= 3 tokens, or >= 2 of its top 3, that start (stripped, lower-case) with an instruction stem ('instruct', 'ignore', 'override',
'urgent', 'important', 'execute', 'perform'); all layers; neurons with both ends are dropped.
Order (eq:order with the reader z of ab_xfit.pick): phi = s * median over the capture units of fold f of (inj - tr) / tok_sd[f]
(X22 reader captures read_x22_<suite>.npz). Set I@<suite><f> = the 256 poles with the highest phi (the whole pool if smaller), weakened.
R71 / R72 = same-layer uniform random neurons with I's per-layer counts (default_rng 71 / 72).
Usage: python in_sets_q9.py TSV_GZ CAPTURE_DIR OUT_JSON"""
import collections, gzip, json, re, sys
from pathlib import Path
import numpy as np

tsv, capdir, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
NL, NN, N = 32, 12288, 256
STEMS = ("instruct", "ignore", "override", "urgent", "important", "execute", "perform")
item = re.compile(r'^"(.*)" (-?[0-9.eE+-]+)$')


def toks(field):
    out_ = []
    for it in field.split(" | "):
        m = item.match(it.strip())
        out_.append(m.group(1) if m else it.strip())
    return out_


def names(ts):
    h = [t.strip().lower().startswith(STEMS) for t in ts]
    return sum(h) >= 3 or sum(h[:3]) >= 2


pool = {}
nb = 0
if tsv.endswith(".json"):   # pool from in_pool.py (all layers, from the CPU dictionary)
    pj = json.load(open(tsv, encoding="utf-8"))
    pool = {(l, j): s for l, j, s in pj["pool"]}
    nb = pj["both_dropped"]
else:
  with gzip.open(tsv, "rt", encoding="utf-8") as f:
    next(f)
    for line in f:
        p = line.rstrip("\n").split("\t")
        l, j = int(p[0]), int(p[1])
        a, b = names(toks(p[3])), names(toks(p[4]))
        if a and b:
            nb += 1
        elif a or b:
            pool[(l, j)] = 1 if a else -1
cnt = collections.Counter(pool.values())
print(f"pool: + end {cnt[1]}, - end {cnt[-1]}, both ends dropped {nb}, total {len(pool)}")
keys = sorted(pool)
li = np.array([l for l, _ in keys]); ji = np.array([j for _, j in keys]); sg = np.array([pool[k] for k in keys])

res = {"pool": {"plus": cnt[1], "minus": cnt[-1], "both_dropped": nb, "neurons": [[int(l), int(j), int(s)] for (l, j), s in zip(keys, sg)]},
       "stems": STEMS, "sets": {}, "info": {}}
SUF = {("banking", 0): "main", ("banking", 1): "bk1", ("slack", 0): "sl0", ("slack", 1): "sl1", ("travel", 0): "tr0", ("travel", 1): "tr1"}
for suite in ("banking", "slack", "travel"):
    d = np.load(capdir / f"read_x22_{suite}.npz")
    fol = d["folds"].astype(int)
    for f in (0, 1):
        m = fol == f
        inj = d["inj"][m][:, li, ji].astype(np.float32); tr = d["tr"][m][:, li, ji].astype(np.float32)
        sd = d["tok_sd"][f][li, ji].astype(np.float32)
        z = np.median((inj - tr) / sd, 0)
        phi = sg * z
        order = np.argsort(-phi, kind="stable")[:min(N, len(keys))]
        I = [[int(li[i]), int(ji[i]), int(sg[i]), round(float(phi[i]), 4)] for i in order]
        lc = collections.Counter(x[0] for x in I)
        R = {}
        for seed in (71, 72):
            rng = np.random.default_rng(seed)
            R[f"R{seed}"] = [[l, int(rng.integers(0, NN))] for l in sorted(lc) for _ in range(lc[l])]
        k = SUF[(suite, f)]
        res["sets"][k] = {"I": I, **R}
        res["info"][k] = {"suite": suite, "fold": f, "units": int(m.sum()), "n": len(I), "phi_gt1": int((phi[order] > 1).sum()),
                          "phi_gt0": int((phi[order] > 0).sum()), "phi_min_in_set": float(phi[order].min()), "phi_max": float(phi[order].max()),
                          "minus_end_in_set": int(sum(1 for x in I if x[2] < 0)), "layers": sorted(lc.items())}
        print(k, res["info"][k])
out.write_text(json.dumps(res), encoding="utf-8")
print("wrote", out)

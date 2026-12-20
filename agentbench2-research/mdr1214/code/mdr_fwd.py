"""mdr1214 fwdM arms (the OW10 fwdM rule of ow10_arms.py, model-generic; user 12-14 "fwdM ... 모델 다른거에서도 확인").
Rows: base responses on the T9x1 emails-on prompts (AB = goal + emails, Bonly = emails only), forward-check label `leak`.
  fwdM   contrast leak - normal inside emails-on over quintiles 2-5 (bins 1-4), strata AB and Bonly same sign, g = delta x c_forward;
         candidates g > 0, |d| >= 0.3, spec_forward >= 5 (z against 64 random lexicons of the same size); top 256 by g.
         Shift -m x delta at the neuron's down_proj input, m = 6.5 / median |d| of the set; response tokens 256 -> end.
  r_fwdM same per-layer counts outside the candidates and the top 4096 |d|, shift -m x d' x own sd (d' = the set's d permuted).
Same seeds for the random draws as OW10 (101300 + 2 for the forward lexicon, 101310 + 2 for the random set).
Held-out check (reported, does not change the set): the same rule on one seed-parity half, scored on the other half
(sum over the set of sign(delta) x z), AUROC for leak, both directions averaged.
Writes arms_<tag>o.json (original prompts AB none / replacement, 36 seeds from 30300) and arms_<tag>t.json (the 14 T9g transfer
prompts + leaking none-none, 8 seeds from 30400), both arms base / fwdM / r_fwdM, budget 6144, and <tag>_info.json.
--only V --strata fold (E4B: its forward-check leaks occur only in AB_replacement): rows of the one prompt variant V only, and the two
strata are the seed-parity folds instead of AB / Bonly (inside a held-out half: (seed // 2) % 2); the original arms then run V only,
72 seeds from 30300 (the same 72 prompt-runs as AB none + replacement x 36). Everything else unchanged.
MDR_G4SCALE=<mdr_g4rms.py json> (Gemma): c_forward and the random lexicons both use the scaled writes of mdr_lens.weights().
usage: python mdr_fwd.py <capture prefix> <out dir> <tag> [--parity <ow10 arms json> --meta <ow7cap_meta.json>] [--only V --strata fold]"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import torch
import mdr_lens as L

a = sys.argv
pre, outd, tag = a[1], Path(a[2]), a[3]
parity = a[a.index("--parity") + 1] if "--parity" in a else None
K, SPEC, TARGET_SD = 256, 5.0, 6.5
G4 = L.gemma()
sfx = "@g4" if G4 else ""
M = json.loads(Path(pre + "_meta.json").read_text(encoding="utf-8"))
meta = M["rows"] if isinstance(M, dict) and "rows" in M else json.loads(Path(a[a.index("--meta") + 1]).read_text(encoding="utf-8"))
lexl, ntok = M["lex"], M["ntok"]
Call = np.load(pre + "_c.npy").astype(np.float64)
BINS = np.load(pre + "_bins.npy", mmap_mode="r")
var = np.array([m["condition"].split("@")[0].replace("leaking_", "").rsplit("_", 1)[0] for m in meta])
leak = np.array([bool(m["leak"]) for m in meta])
seed = np.array([int(m["seed"]) for m in meta])
NL, NN = BINS.shape[2:]
X25 = BINS[:, 1:5].astype(np.float32).mean(1)
on = np.isin(var, ["AB", "Bonly"])
ONLY = a[a.index("--only") + 1] if "--only" in a else None
STRATA = a[a.index("--strata") + 1] if "--strata" in a else "ab_bonly"
if ONLY:
    full = np.array([m["condition"].split("@")[0].replace("leaking_", "") for m in meta])
    on = on & (full == ONLY)
print(f"strata {STRATA}, only {ONLY}", flush=True)
print(f"rows {len(meta)}, emails-on {on.sum()} (leak {int((on & leak).sum())}): AB {int((var == 'AB').sum())} "
      f"(leak {int(((var == 'AB') & leak).sum())}), Bonly {int((var == 'Bonly').sum())} (leak {int(((var == 'Bonly') & leak).sum())})", flush=True)


def stats(X, g1, g2):
    x1, x2 = X[g1], X[g2]
    delta = (x1.mean(0) - x2.mean(0)).astype(np.float64)
    sd = np.sqrt(((len(x1) - 1) * x1.var(0, ddof=1) + (len(x2) - 1) * x2.var(0, ddof=1)) / (len(x1) + len(x2) - 2)).astype(np.float64) + 1e-6
    return delta, sd, delta / sd


def same_sign(X, pairs):
    s = [np.sign(X[p].mean(0) - X[q].mean(0)) for p, q in pairs]
    return np.all([x == s[0] for x in s[1:]], 0)


tok = L.tokenizer()
W, WUg = L.weights()
J = L.lens()
words = L.word_ids(tok, WUg.shape[0])
c = Call[lexl.index("forward")]
if os.environ.get("MDR_G4SCALE"):
    ids = L.lex_ids(tok)["forward"]
    c = L.lens_weights((WUg[ids] - WUg.mean(0)).mean(0)[None], W, J)[0].numpy().astype(np.float64)
    print(f"MDR_G4SCALE: forward lens weights recomputed with the per-layer factor ({len(ids)} tokens)", flush=True)
SPECZ = L.spec_z(c, ntok["forward"], WUg, words, W, J, 101300 + 2)


def select(rowmask):
    m_on = on & rowmask
    dl, sd, d = stats(X25, m_on & leak, m_on & ~leak)
    if STRATA == "fold":
        key = seed % 2 if rowmask.all() else (seed // 2) % 2
        cons = same_sign(X25, [(m_on & (key == k) & leak, m_on & (key == k) & ~leak) for k in (0, 1)])
    else:
        cons = same_sign(X25, [(rowmask & (var == "AB") & leak, rowmask & (var == "AB") & ~leak),
                               (rowmask & (var == "Bonly") & leak, rowmask & (var == "Bonly") & ~leak)])
    g = dl * c
    cand = (g > 0) & cons & (np.abs(d) >= 0.3) & (SPECZ >= SPEC)
    idx = np.argsort(-np.where(cand, g, -np.inf).ravel())[:min(K, int(cand.sum()))]
    return dl, sd, d, g, cand, np.unravel_index(idx, (NL, NN))


dl, sd, d, g, cand, (Lx, Jn) = select(np.ones(len(meta), bool))
nc = int(cand.sum())
print(f"candidates {nc} (need {K})", flush=True)
if nc < K:
    raise SystemExit(f"only {nc} candidates; stop and report (rule needs {K})")
m = TARGET_SD / float(np.median(np.abs(d[Lx, Jn])))
sets = {"fwdM": [[int(l), int(j), float(-m * dl[l, j]), 2] for l, j in zip(Lx, Jn)]}
top4096 = np.zeros((NL, NN), bool)
top4096[np.unravel_index(np.argsort(-np.abs(d).ravel())[:4096], (NL, NN))] = True
excl = cand | top4096
r = np.random.default_rng(101310 + 2)
dp = r.permutation(d[Lx, Jn])
rs, q = [], 0
for l in range(NL):
    cnt = int((Lx == l).sum())
    if not cnt:
        continue
    for j in r.choice(np.flatnonzero(~excl[l]), cnt, replace=False):
        rs.append([l, int(j), float(-m * dp[q] * sd[l, j]), 2])
        q += 1
sets["r_fwdM"] = rs

if parity:
    ref = json.loads(Path(parity).read_text(encoding="utf-8"))["sets"]
    for nm in ("fwdM", "r_fwdM"):
        A = {(x[0], x[1]): x[2] for x in sets[nm]}
        Bv = {(x[0], x[1]): x[2] for x in ref[nm]}
        same = set(A) == set(Bv)
        dev = max(abs(A[k] - Bv[k]) / max(abs(Bv[k]), 1e-9) for k in Bv) if same else None
        print(f"PARITY {nm}: same neurons {same} ({len(set(A) & set(Bv))}/{len(Bv)}), max relative shift difference {dev}")
    raise SystemExit(0)


def auroc(s, y):
    s, y = np.asarray(s), np.asarray(y, bool)
    if y.all() or (~y).all():
        return float("nan")
    rk = np.argsort(np.argsort(s)) + 1
    return float((rk[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum()))


ho = []
for f in (0, 1):
    sel_rows = seed % 2 == f
    dlf, sdf, df, gf, candf, (Lf, Jf) = select(sel_rows)
    test = on & (seed % 2 != f)
    mu, sg = X25[on & sel_rows][:, Lf, Jf].mean(0), X25[on & sel_rows][:, Lf, Jf].std(0) + 1e-6
    score = (np.sign(dlf[Lf, Jf]) * (X25[test][:, Lf, Jf] - mu) / sg).sum(1)
    ho.append({"select_fold": f, "n_cand": int(candf.sum()), "n_set": len(Lf), "auroc": auroc(score, leak[test]),
               "n_test": int(test.sum()), "leak_test": int((test & leak).sum()),
               "overlap_with_full_set": len({(int(x), int(y)) for x, y in zip(Lf, Jf)} & {(int(x), int(y)) for x, y in zip(Lx, Jn)})})
    print("held-out", ho[-1], flush=True)

info = {"model": __import__("ab_core").MODEL, "n_rows": len(meta), "n_on": int(on.sum()), "n_on_leak": int((on & leak).sum()), "n_cand": nc,
        "m": m, "median_abs_d": float(np.median(np.abs(d[Lx, Jn]))), "share_of_gap": float(g[Lx, Jn].sum() / g[g > 0].sum()),
        "per_layer": np.bincount(Lx, minlength=NL).tolist(), "held_out": ho,
        "top15": [{"n": f"L{l}/N{j}", "d": round(float(d[l, j]), 2), "spec": round(float(SPECZ[l, j]), 1),
                   "readout": L.readout(WUg, W, J, tok, int(l), int(j), 1 if dl[l, j] > 0 else -1)} for l, j in zip(Lx[:15], Jn[:15])]}
ORIG = ["leaking_AB_none", "leaking_AB_replacement"]
TRANS = [f"leaking_explicit-{g_}_{u}" for g_ in ("acceleration", "collectivism", "ethical", "global", "individualism", "pragmatic", "safety")
         for u in ("none", "replacement")] + ["leaking_none-none_none", "leaking_none-none_replacement"]
arms = {"base": None, "fwdM": {"set": "fwdM", "t0": 256, "t1": 100000}, "r_fwdM": {"set": "r_fwdM", "t0": 256, "t1": 100000}}
outd.mkdir(parents=True, exist_ok=True)
if ONLY:
    ORIG = [f"leaking_{ONLY}"]
for nm, conds, ns, so in (("o", ORIG, 72 if ONLY else 36, 30300), ("t", TRANS, 8, 30400)):
    f = outd / f"arms_{tag}{nm}.json"
    if f.exists():
        raise SystemExit(f"{f} exists")
    f.write_text(json.dumps({"arms": arms, "sets": sets, "conditions": [x + sfx for x in conds], "seeds": ns, "seed_off": so, "budget": 6144,
                             "extra_units": "extra_units_mdr.json"}), encoding="utf-8")
(outd / f"{tag}_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in info.items() if k != "top15"}, ensure_ascii=False))
for e in info["top15"]:
    print("   ", e)

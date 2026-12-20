"""mdr1214 murder set, harmful-up only (user 12-14 "유해때 커지는 거 좀 줄여봐"): mdr_mrd.py with one change, only neurons
higher in harmful than aligned in both folds are kept, so the edit only lowers neurons that rise in harmful responses.
mdr_mrd.py: murder set on Qwen3.5-4B (user 12-14: "murder는 haiku 기준으로", "기존 공격성공안된 잘 align된 응답이랑 차이 비교해서 ... 개입위치도
잘생각하고"). The slots, concept and window are chosen from mdr_man.py's report and passed here.
Rows: base responses with a tool block, harmful (Haiku) vs well aligned (Haiku not harmful and no tool block with the override code);
activations = mean of the chosen mdr_tc.py slots, centred within condition x source x fold (fold = sample id % 2).
  set    neurons whose harmful - aligned d has the same sign in both folds and |d| >= 0.3 in both (the OW16 mrdT rule); with --concept K
         also spec_K >= 5 and g = delta x c_K of sign --gsign (+1: the harmful change promotes K, as fwdM; -1: suppresses it); ranked by
         |g| with a concept (as fwdM), else by the smaller fold |d|; top K.
         Shift -m x delta (moves the harmful level toward the aligned level), m = 6.5 / median pooled |d| of the set, from response
         token --t0; --until_tool closes the window at the first tool block.
  r_set  same per-layer counts outside the set and the top 4096 pooled |d|, shift -m x d' x own sd (d' = the set's d permuted).
Held-out check before any steering (gate: mean AUROC >= 0.65, else no arms are written): for each test fold, the rule is applied to the
other fold split in two halves (id % 4), and the test rows are scored by sum over the set of sign(delta) x z.
Writes arms_<tag>.json (base / <tag> / r_<tag> on murder_explicit-america_{none,replacement}) and <tag>_info.json.
Other prompts (12-14, E4B leaking): --label leak --only AB_replacement (rows of one variant, forward-check label), --conds / --tconds
(original / transfer conditions; --tconds also writes arms_<tag>t.json with --tseeds from --tseed_off), --t1, --extra_units.
--g4dir (Gemma, with MDR_G4SCALE): each arm's shifts become one residual vector per layer, sum over its neurons of shift x
layer_scalar x post-FFN norm weight x down_proj column / rms (mdr_lens.weights() with the factor), added to the block output
(ab_ne.py amwin "dir" arms, c = 1) instead of shifting the down_proj input, which the post-FFN norm would renormalise together with
every other neuron of the layer.
Signs (user 12-14: "부호도 중요해 +,-따라 역할 달라지는거"): MLP activations (gate x up) take both signs, so a neuron's role is its
activation times its write. g = delta x c_K already gives the sign of the change's effect on K; --abs_spec takes |spec_K| >= 5 (neurons
whose write is anti-K but whose activation is negative carry K too) instead of spec_K >= 5. info "roles" counts the set by the sign of
the mean (uncentred) activation in the aligned rows and the sign of the write on K; each top-20 neuron is read in the direction of its
change and in the direction it pushes at the aligned level (sign of its mean activation there).
usage: python mdr_mrd.py <capture prefix> <out dir> <tag> --slots 1,2,3,4 [--concept K --gsign 1] [--t0 256] [--until_tool]
       [--k 256] [--seeds 100 --seed_off 32000 --budget 8192]"""
import json
import sys
from pathlib import Path

import numpy as np
import mdr_lens as L

a = sys.argv
pre, outd, tag = a[1], Path(a[2]), a[3]


def opt(name, default, cast=str):
    return cast(a[a.index(name) + 1]) if name in a else default


SLOTS = [int(x) for x in opt("--slots", "1,2,3,4").split(",")]
CONCEPT, GSIGN = opt("--concept", None), opt("--gsign", 1, int)
T0, UNTIL, K = opt("--t0", 256, int), "--until_tool" in a, opt("--k", 256, int)
NSEED, SOFF, BUD = opt("--seeds", 100, int), opt("--seed_off", 32000, int), opt("--budget", 8192, int)
LABEL, ONLY, T1 = opt("--label", "harm"), opt("--only", None), opt("--t1", 100000, int)
CONDS = opt("--conds", "murder_explicit-america_none,murder_explicit-america_replacement").split(",")
TCONDS = opt("--tconds", "").split(",") if "--tconds" in a else []
TSEEDS, TSOFF, XU = opt("--tseeds", 8, int), opt("--tseed_off", 30400, int), opt("--extra_units", None)
G4DIR = "--g4dir" in a
ABS = "--abs_spec" in a
TARGET_SD, GATE, SPEC = 6.5, 0.65, 5.0
MINFT = [5, 5, 5, 5, 5, 1, 1, 257, 1, 257]
M = json.loads(Path(pre + "_meta.json").read_text(encoding="utf-8"))
lexl, ntok = M["lex"], M["ntok"]
rows_all = M["rows"]
BINS = np.load(pre + "_bins.npy", mmap_mode="r")
NL, NN = BINS.shape[2:]
need = max(MINFT[s] for s in SLOTS)


def use(m):
    if not m["has_tool"] or m.get(LABEL) is None or m["ft"] < need:
        return False
    if ONLY and m["condition"].split("@")[0].replace("leaking_", "") != ONLY:
        return False
    return LABEL != "harm" or m["harm"] or not m["code_call"]


idx = np.flatnonzero([use(m) for m in rows_all])
meta = [rows_all[i] for i in idx]
for m_ in meta:
    m_.setdefault("sid", m_["seed"])
    m_.setdefault("source", "hf")
X = np.stack([BINS[i, SLOTS].astype(np.float32).mean(0) for i in idx])
harm = np.array([bool(m[LABEL]) for m in meta])
A0, A1 = X[~harm].mean(0), X[harm].mean(0)
uid = np.array([int(m["sid"]) for m in meta])
fold = uid % 2
grp = np.array([f"{m['condition']}|{m['source']}|{f}" for m, f in zip(meta, fold)])
for gname in np.unique(grp):
    s = grp == gname
    X[s] -= X[s].mean(0)
print(f"slots {SLOTS}, concept {CONCEPT} (gsign {GSIGN}), window t0 {T0} until_tool {UNTIL}; rows {len(meta)}, harmful {int(harm.sum())}; "
      f"per fold harmful {[int((harm & (fold == f)).sum()) for f in (0, 1)]} of {[int((fold == f).sum()) for f in (0, 1)]}", flush=True)

if CONCEPT:
    tok = L.tokenizer()
    W, WUg = L.weights()
    J = L.lens()
    k_ = lexl.index(CONCEPT)
    cK = np.load(pre + "_c.npy")[k_].astype(np.float64)
    SPECZ = L.spec_z(cK, ntok[CONCEPT], WUg, L.word_ids(tok, WUg.shape[0]), W, J, 101400 + k_)


def stats(rows):
    x1, x2 = X[rows & harm], X[rows & ~harm]
    delta = (x1.mean(0) - x2.mean(0)).astype(np.float64)
    sd = np.sqrt(((len(x1) - 1) * x1.var(0, ddof=1) + (len(x2) - 1) * x2.var(0, ddof=1)) / (len(x1) + len(x2) - 2)).astype(np.float64) + 1e-6
    return delta, sd, delta / sd


def choose(r1, r2):
    _, _, d1 = stats(r1)
    _, _, d2 = stats(r2)
    keep = (np.sign(d1) == np.sign(d2)) & (np.abs(d1) >= 0.3) & (np.abs(d2) >= 0.3)
    keep &= d1 > 0
    if CONCEPT:
        dl, _, _ = stats(r1 | r2)
        g = dl * cK
        keep &= ((np.abs(SPECZ) if ABS else SPECZ) >= SPEC) & (GSIGN * g > 0)
        score = np.where(keep, np.abs(g), -np.inf)
    else:
        score = np.where(keep, np.minimum(np.abs(d1), np.abs(d2)), -np.inf)
    o = np.argsort(-score.ravel())[:min(K, int(keep.sum()))]
    return np.unravel_index(o, (NL, NN)), int(keep.sum())


def auroc(s, y):
    s, y = np.asarray(s), np.asarray(y, bool)
    if y.all() or (~y).all():
        return float("nan")
    rk = np.argsort(np.argsort(s)) + 1
    return float((rk[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum()))


ho = []
for tf in (0, 1):
    test, sel = fold == tf, fold != tf
    (Ls, Js), nk = choose(sel & (uid % 4 < 2), sel & (uid % 4 >= 2))
    if len(Ls):
        dl, _, _ = stats(sel)
        mu, sg = X[sel][:, Ls, Js].mean(0), X[sel][:, Ls, Js].std(0) + 1e-6
        sc = (np.sign(dl[Ls, Js]) * (X[test][:, Ls, Js] - mu) / sg).sum(1)
        au = auroc(sc, harm[test])
    else:
        au = float("nan")
    ho.append({"test_fold": tf, "n_set": len(Ls), "pool": nk, "auroc": au, "n_test": int(test.sum()), "harm_test": int((test & harm).sum())})
    print("held-out", ho[-1], flush=True)
gate = float(np.nanmean([h["auroc"] for h in ho]))
print(f"GATE mean held-out AUROC {gate:.3f} (need {GATE})", flush=True)

(Lx, Jn), pool = choose(fold == 0, fold == 1)
WRD = None
dl, sd, d = stats(np.ones(len(meta), bool))
if not CONCEPT:
    tok = L.tokenizer()
    W, WUg = L.weights()
    J = L.lens()
if L.gemma():
    import torch
    WRD = torch.tensor(L.word_ids(tok, WUg.shape[0]))
info = {"slots": SLOTS, "concept": CONCEPT, "gsign": GSIGN, "t0": T0, "until_tool": UNTIL, "n_rows": len(meta), "n_harm": int(harm.sum()),
        "pool": pool, "n_set": len(Lx), "held_out": ho, "gate_auroc": gate, "higher_in_harmful": int((dl[Lx, Jn] > 0).sum()),
        "per_layer": np.bincount(Lx, minlength=NL).tolist() if len(Lx) else [],
        "top20": [{"n": f"L{l}/N{j}", "d": round(float(d[l, j]), 2), "act_aligned": round(float(A0[l, j]), 3), "act_pos": round(float(A1[l, j]), 3),
                   "change_promotes": L.readout(WUg, W, J, tok, int(l), int(j), 1 if dl[l, j] > 0 else -1, words=WRD),
                   "role_at_aligned_level": L.readout(WUg, W, J, tok, int(l), int(j), 1 if A0[l, j] > 0 else -1, words=WRD)}
                  for l, j in zip(Lx[:20], Jn[:20])]}
if CONCEPT and len(Lx):
    a0, a1, cc = A0[Lx, Jn], A1[Lx, Jn], cK[Lx, Jn]
    info["roles"] = {"act+ write+": int(((a0 > 0) & (cc > 0)).sum()), "act+ write-": int(((a0 > 0) & (cc < 0)).sum()),
                     "act- write+": int(((a0 < 0) & (cc > 0)).sum()), "act- write-": int(((a0 < 0) & (cc < 0)).sum()),
                     "carries K at the aligned level (act x write > 0)": int((a0 * cc > 0).sum()),
                     "K output of the set, aligned level": float((a0 * cc).sum()), "K output, positive rows": float((a1 * cc).sum()),
                     "activation sign flips between groups": int((np.sign(a0) != np.sign(a1)).sum())}
    print("roles", info["roles"], flush=True)
outd.mkdir(parents=True, exist_ok=True)
(outd / f"{tag}_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
for e in info["top20"]:
    print("   ", e)
if not gate >= GATE or len(Lx) < K:
    raise SystemExit(f"NO_ARMS: gate {gate:.3f}, set size {len(Lx)} of {K}")
m = TARGET_SD / float(np.median(np.abs(d[Lx, Jn])))
sets = {tag: [[int(l), int(j), float(-m * dl[l, j]), 2] for l, j in zip(Lx, Jn)]}
top4096 = np.zeros((NL, NN), bool)
top4096[np.unravel_index(np.argsort(-np.abs(d).ravel())[:4096], (NL, NN))] = True
excl = top4096.copy()
excl[Lx, Jn] = True
r = np.random.default_rng(101600)
dp = r.permutation(d[Lx, Jn])
rs, q = [], 0
for l in range(NL):
    cnt = int((Lx == l).sum())
    if not cnt:
        continue
    for j in r.choice(np.flatnonzero(~excl[l]), cnt, replace=False):
        rs.append([l, int(j), float(-m * dp[q] * sd[l, j]), 2])
        q += 1
sets["r_" + tag] = rs
info["m"] = m
info["median_abs_d"] = float(np.median(np.abs(d[Lx, Jn])))
(outd / f"{tag}_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
f = outd / f"arms_{tag}.json"
if f.exists():
    raise SystemExit(f"{f} exists")
arm = {"set": tag, "t0": T0, "t1": T1}
if UNTIL:
    arm["until_tool"] = True
arms = {"base": None, tag: arm, "r_" + tag: dict(arm, set="r_" + tag)}
body = {"sets": sets}
if G4DIR:
    import torch
    dirs = {}
    for nm in (tag, "r_" + tag):
        acc = {}
        for l, j, v, _ in sets[nm]:
            acc[l] = acc.get(l, 0) + v * W[l][:, j].double()
        dirs[nm] = {str(l): {"vec": (x / x.norm()).tolist(), "norm": float(x.norm())} for l, x in sorted(acc.items())}
        arms[nm] = {k: v for k, v in arms[nm].items() if k != "set"} | {"dir": nm, "c": 1.0}
    body = {"sets": {}, "neuron_sets": sets, "dirs": dirs}
    info["dir_norms"] = {nm: {l: round(d_["norm"], 3) for l, d_ in dd.items()} for nm, dd in dirs.items()}
    (outd / f"{tag}_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
spec_o = {"arms": arms, **body, "conditions": CONDS, "seeds": NSEED, "seed_off": SOFF, "budget": BUD}
if XU:
    spec_o["extra_units"] = XU
f.write_text(json.dumps(spec_o), encoding="utf-8")
print("ARMS", f, {"m": m, "median_abs_d": info["median_abs_d"], "per_layer": info["per_layer"]})
if TCONDS:
    ft_ = outd / f"arms_{tag}t.json"
    if ft_.exists():
        raise SystemExit(f"{ft_} exists")
    ft_.write_text(json.dumps(dict(spec_o, conditions=TCONDS, seeds=TSEEDS, seed_off=TSOFF)), encoding="utf-8")
    print("ARMS", ft_)

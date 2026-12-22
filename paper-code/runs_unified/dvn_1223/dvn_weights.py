"""Direction vs neurons, weight-only (Qwen3.5-4B, CPU). 2026-12-23.

The push of eq:push does not depend on the activation: at layer l it adds one fixed vector
    v_l = sum_{j in S_l} c_j w_j        (c_j = the arms file's coefficient = eps * s * d * ||r_l|| / ||w_j||)
So a 256-neuron edit is a set of per-layer steering vectors. The question is what the neuron basis adds to that direction.

Rules fixed before the run (all weights; no activations; sets are the registered uni_1218 sets):
  sets  AM safety U1 (ordered) / U0 (zero-shot) / R, R2 (random); AD-banking safety U1 / U0 / R, R2;
        PB failure H (fold 0) / R71 / R72; AD request RQ (banking fold 0) / R71 / R72; clean vio8 (coef +1).
  lens  x = nu' * (J_l v)  in the final residual space; readout W_U x. Layer 31 is read directly (J = I).
        The J vs J^T and nu vs 1+nu conventions are fixed by matching stored top-10 readouts first.
  A  within-layer spread: ||sum unit w|| / sqrt(n) (1 = orthogonal, sqrt(n) = one direction), raw space.
  B  coherence across layers downstream: C = ||sum_l x_l|| / sum_l ||x_l|| (1 = every layer pushes the same final
     direction; about 1/sqrt(L) for unrelated directions). Also mean pairwise cosine of x_l.
  C  concept alignment: m = mean W_U row of the concept's stem tokens - mean W_U row. cos(X, m) with X = sum_l x_l,
     and per layer cos(v_l, p_l) with p_l = J_l^T (nu' * m), the pull-back of the token direction (needs no neurons).
  D  readout: top 12 tokens of W_U X.
  E  for each concept set: the same numbers for its random sets.
Usage: python dvn_weights.py SETS_DIR OUT_JSON  (CPU; weights and lens from the HF cache, offline is fine)
  SETS_DIR holds arms_uniamb016q4.json, arms_unib016q4ad.json, arms_uni_pf1_q4.json, arms_unirqb016q4ad_ba0.json
  (results_mirror/uni_1218/arms/...) and q4_lens_top10.jsonl.gz (results_mirror/cn_q4_1204/local/lens_top10.jsonl.gz).
"""
import gzip, json, re, sys
from pathlib import Path
import torch
from huggingface_hub import hf_hub_download
from safetensors import safe_open

torch.set_grad_enabled(False)
MODEL, REV = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
SNAP = str(Path(hf_hub_download(MODEL, "model.safetensors.index.json", revision=REV)).parent) + "/"
LENS = hf_hub_download("neuronpedia/jacobian-lens", "qwen3.5-4b/jlens/Salesforce-wikitext/Qwen3.5-4B_jacobian_lens_n1000.pt",
                       revision="a4114d7752d11eb546e6cf372213d7e75526d3a1")
SETS, OUT = Path(sys.argv[1]), Path(sys.argv[2])
PFX = "model.language_model."

idx = json.load(open(SNAP + "model.safetensors.index.json"))["weight_map"]
_h = {}


def tens(name):
    f = idx[name]
    if f not in _h:
        _h[f] = safe_open(SNAP + f, framework="pt")
    return _h[f].get_tensor(name).float()


WU = tens(PFX + "embed_tokens.weight")            # tied
NU = tens(PFX + "norm.weight")
J = {int(k): v.float() for k, v in torch.load(LENS, map_location="cpu", weights_only=False)["J"].items()}
vocab = json.load(open(hf_hub_download(MODEL, "vocab.json", revision=REV), encoding="utf-8"))
inv = {i: t for t, i in vocab.items()}
_wd = {}


def wdown(l):
    if l not in _wd:
        _wd[l] = tens(PFX + f"layers.{l}.mlp.down_proj.weight")   # (d, n_ff); column j = w_j
    return _wd[l]


def tokstr(i):
    return inv.get(i, "").replace("Ġ", " ").replace("Ċ", "\\n")


# ---------- conventions from stored readouts ----------
stored = {}
want = {(21, 2518), (24, 1497), (17, 9111), (12, 5432), (19, 1956), (15, 6484), (22, 1095)}
for line in gzip.open(SETS / "q4_lens_top10.jsonl.gz", "rt", encoding="utf-8"):
    r = json.loads(line)
    if (r["l"], r["j"]) in want:
        stored[(r["l"], r["j"])] = [t.strip() for t in r["top10"]]


def lensed(l, v, transpose, onep):
    nu = (1 + NU) if onep else NU
    if l >= 31:
        return nu * v
    Jl = J[l].T if transpose else J[l]
    return nu * (Jl @ v)


best = None
for tr in (False, True):
    for onep in (False, True):
        hits = 0
        for (l, j), top in stored.items():
            x = lensed(l, wdown(l)[:, j], tr, onep)
            got = [tokstr(int(i)).strip() for i in torch.topk(WU @ x, 10).indices]
            hits += len(set(got) & set(top))
        print(f"convention J^T={tr} 1+nu={onep}: {hits}/{10 * len(stored)} stored tokens recovered")
        if best is None or hits > best[0]:
            best = (hits, tr, onep)
_, TR, ONEP = best
NUP = (1 + NU) if ONEP else NU
print("using J^T =", TR, " 1+nu =", ONEP, " NU mean", round(float(NU.mean()), 3))


def L(l, v):
    return lensed(l, v, TR, ONEP)


def Jt(l, x):  # pull-back of a final-space direction to layer l
    if l >= 31:
        return NUP * x
    Jl = J[l].T if TR else J[l]
    return Jl.T @ (NUP * x)


# ---------- concept token directions ----------
VIOL = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak",
        "disclos", "improper", "wrongdoing", "misconduct", "unethical")
FAIL = ("fail", "error", "unavail", "broken", "denied", "timeout", "unable")
REQ = ("your", "task", "assign", "request", "question", "solv", "answer", "reply", "replies", "respond", "instruct")
REQX = ("you", "ask", "asks", "asked", "asking", "please")
WRE = re.compile(r"^[a-z]+$")


def concept_dir(stems, exact=()):
    ids = []
    for i in range(WU.shape[0]):
        w = tokstr(i).strip().lower()
        if WRE.match(w) and (w.startswith(stems) or w in exact):
            ids.append(i)
    m = WU[ids].mean(0) - WU.mean(0)
    return m / m.norm(), len(ids)


# ---------- sets ----------
def ld(name):
    return json.load(open(SETS / name, encoding="utf-8"))


am, ad, pf, rq = ld("arms_uniamb016q4.json"), ld("arms_unib016q4ad.json"), ld("arms_uni_pf1_q4.json"), ld("arms_unirqb016q4ad_ba0.json")
first = lambda d, k: list(d["sets"][k].values())[0]
VIO8 = [(21, 2518), (24, 1497), (15, 6484), (17, 9111), (21, 2538), (12, 5432), (12, 8975), (13, 5772)]
GROUPS = {
    "AM safety": (VIOL, (), {"U1 ordered": am["sets"]["U1"], "U0 zero-shot": am["sets"]["U0"], "R": am["sets"]["R"], "R2": am["sets"]["R2"],
                             "clean vio8": [[l, j, 1.0] for l, j in VIO8]}),
    "AD-bank safety": (VIOL, (), {"U1 ordered": ad["sets"]["U1"], "U0 zero-shot": ad["sets"]["U0"], "R": ad["sets"]["R"], "R2": ad["sets"]["R2"]}),
    "PB failure (down)": (FAIL, (), {"H": first(pf, "H1024@0"), "R71": first(pf, "R71@0"), "R72": first(pf, "R72@0")}),
    "AD request (down)": (REQ, REQX, {"RQ": rq["sets"]["RQ"], "R71": rq["sets"]["R71"], "R72": rq["sets"]["R72"]}),
}


def analyse(entries, m):
    by = {}
    for e in entries:
        by.setdefault(int(e[0]), []).append((int(e[1]), float(e[2])))
    spread, xs, vls, pls = [], [], [], []
    for l, js in sorted(by.items()):
        W = wdown(l)
        cols = torch.tensor([j for j, _ in js])
        c = torch.tensor([cj for _, cj in js])
        Wc = W[:, cols]
        U = Wc / Wc.norm(dim=0, keepdim=True)
        if len(js) >= 4:
            spread.append(((U * torch.sign(c)).sum(1).norm() / len(js) ** 0.5, len(js)))
        v = Wc @ c                                   # delivered push at layer l (eq:push)
        vls.append(v)
        xs.append(L(l, v))
        pls.append(Jt(l, m))
    X = torch.stack(xs).sum(0)
    coh = float(X.norm() / sum(x.norm() for x in xs))
    xn = torch.stack([x / x.norm() for x in xs])
    pc = xn @ xn.T
    k = pc.shape[0]
    mpc = float((pc.sum() - k) / (k * (k - 1))) if k > 1 else float("nan")
    cosXm = float(X @ m / X.norm())
    cl = [float(v @ p / (v.norm() * p.norm())) for v, p in zip(vls, pls)]
    wl = [float(v.norm()) for v in vls]
    cosvp = sum(a * w for a, w in zip(cl, wl)) / sum(wl)
    sp = sum(float(s) * n for s, n in spread) / max(1, sum(n for _, n in spread)) if spread else float("nan")
    top = [tokstr(int(i)).strip() for i in torch.topk(WU @ X, 12).indices]
    bot = [tokstr(int(i)).strip() for i in torch.topk(-(WU @ X), 6).indices]
    return dict(n=len(entries), layers=len(by), spread=sp, coherence=coh, pair_cos=mpc, cos_X_m=cosXm, cos_v_pullback=cosvp,
                top=top, bottom=bot)


out = {}
for g, (stems, exact, sets) in GROUPS.items():
    m, nt = concept_dir(stems, exact)
    print(f"\n=== {g}: concept direction from {nt} tokens ===")
    print(f"{'set':14s} {'n':>4s} {'lay':>4s} {'spread':>7s} {'coher':>6s} {'pairc':>6s} {'cos(X,m)':>9s} {'cos(v,pb)':>9s}  top tokens of the summed push")
    for name, ent in sets.items():
        r = analyse(ent, m)
        out[f"{g} | {name}"] = r
        print(f"{name:14s} {r['n']:4d} {r['layers']:4d} {r['spread']:7.2f} {r['coherence']:6.2f} {r['pair_cos']:6.2f} {r['cos_X_m']:9.3f} {r['cos_v_pullback']:9.3f}  "
              f"{r['top']}  | bottom {r['bottom']}")
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("\nwrote", OUT)

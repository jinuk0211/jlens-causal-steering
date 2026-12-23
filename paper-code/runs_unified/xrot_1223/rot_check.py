"""Rotation pre-check (rules in PLAN.md, written first). CPU, weights only. 2026-12-23.

Usage: python rot_check.py G4_DIR ARMS_DIR READ_G4 OUT_JSON
  G4_DIR   tensors fetched by fetch_g4.py (embed_tokens, norm, layers.N.mlp.down_proj, layers.N.post_feedforward_layernorm) + tokenizer.json
  ARMS_DIR results_mirror/uni_1218/arms (am_neq4, am_neg4, dojo, pb)
  READ_G4  stored Gemma-4-E4B-it promoted-end readouts (cn2_local_1208/g4/lens_top10.jsonl.gz) for the convention check
Qwen3.5-4B weights, both J-lenses and the Qwen vocabulary come from the HF cache (HF_HUB_CACHE).
"""
import gzip, json, re, sys, time
from pathlib import Path
import torch
from huggingface_hub import hf_hub_download
from safetensors import safe_open

torch.set_grad_enabled(False)
T0 = time.time()
G4D, ARMS, READG, OUT = map(Path, sys.argv[1:5])
ND = 300            # N1 draws per side
NH = 200            # N2 Haar maps
NSH = 20            # shuffled-pair fits (shown)


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


# ------------------------------------------------------------------ Qwen3.5-4B
QM, QREV = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
qidx = hf_hub_download(QM, "model.safetensors.index.json", revision=QREV)
qsnap, qmap = Path(qidx).parent, json.load(open(qidx))["weight_map"]


def qt(n):
    with safe_open(str(qsnap / qmap[n]), framework="pt") as f:
        return f.get_tensor(n)


P = "model.language_model."
WQ = qt(P + "embed_tokens.weight")                      # bf16, tied
NUQ = qt(P + "norm.weight").float()
JQ = {int(k): v.float() for k, v in torch.load(hf_hub_download("neuronpedia/jacobian-lens",
      "qwen3.5-4b/jlens/Salesforce-wikitext/Qwen3.5-4B_jacobian_lens_n1000.pt", revision="a4114d7752d11eb546e6cf372213d7e75526d3a1"),
      map_location="cpu", weights_only=False)["J"].items()}
QL = 32
_qd = {}


def qdown(l):
    if l not in _qd:
        _qd[l] = qt(P + f"layers.{l}.mlp.down_proj.weight")  # (2560, 9216) bf16
    return _qd[l]


def lens_q(l, V):
    return NUQ[:, None] * V if l >= QL - 1 else NUQ[:, None] * (JQ[l] @ V)


# ------------------------------------------------------------------ Gemma-4-E4B-it
WG = torch.load(G4D / "embed_tokens.weight.pt")          # bf16, tied
NUG = torch.load(G4D / "norm.weight.pt").float()
GL = 42
GAM = {l: torch.load(G4D / f"layers.{l}.post_feedforward_layernorm.weight.pt").float() for l in range(GL)}
JG = {int(k): v.float() for k, v in torch.load(hf_hub_download("neuronpedia/jacobian-lens",
      "gemma-4-e4b/jlens/Salesforce-wikitext/gemma-4-E4B_jacobian_lens.pt", revision="d2527c3cdbaa60dd4b65cbca1604921f044e989a"),
      map_location="cpu", weights_only=False)["J"].items()}
assert sorted(JG) == list(range(GL - 1)), sorted(JG)[:3]
_gd = {}


def gdown(l):
    if l not in _gd:
        _gd[l] = torch.load(G4D / f"layers.{l}.mlp.down_proj.weight.pt")  # (2560, 10240) bf16
    return _gd[l]


log("loaded", "WQ", tuple(WQ.shape), "WG", tuple(WG.shape))

# ------------------------------------------------------------------ vocabularies


def b2u():
    bs = list(range(33, 127)) + list(range(161, 173)) + list(range(174, 256))
    cs, n = bs[:], 0
    for b in range(256):
        if b not in bs:
            bs.append(b); cs.append(256 + n); n += 1
    return {chr(c): b for b, c in zip(bs, cs)}


BD = b2u()
qv = json.load(open(hf_hub_download(QM, "vocab.json", revision=QREV), encoding="utf-8"))
QS = {}
for t, i in qv.items():
    if i < WQ.shape[0]:
        try:
            QS[i] = bytes(BD[c] for c in t).decode("utf-8")
        except (KeyError, UnicodeDecodeError):
            pass
gtj = json.load(open(G4D / "tokenizer.json", encoding="utf-8"))
gspecial = {a["id"] for a in gtj.get("added_tokens", [])}
gvoc = gtj["model"]["vocab"]
gitems = gvoc.items() if isinstance(gvoc, dict) else ((p, i) for i, (p, _) in enumerate(gvoc))
GS = {}
for p, i in gitems:
    if i < WG.shape[0] and i not in gspecial and not re.fullmatch(r"<0x[0-9A-Fa-f]{2}>", p):
        GS[i] = p.replace("▁", " ")
inv_q = {}
for i, s in QS.items():
    if s:
        inv_q.setdefault(s, i)
pairs = sorted((inv_q[s], i) for i, s in GS.items() if s and s in inv_q)
log("decoded", len(QS), "Qwen and", len(GS), "Gemma tokens; shared", len(pairs))


def gtok(i):
    return GS.get(i, f"<{i}>").strip()


# ------------------------------------------------------------------ convention checks (Gemma)
U = ARMS


def ldj(p):
    return json.load(gzip.open(p, "rt", encoding="utf-8") if str(p).endswith(".gz") else open(p, encoding="utf-8"))


am_g = ldj(U / "am_neg4/arms_uniamb032g4.json.gz")


def gwrite(l, idx, mode):
    W = gdown(l)[:, idx].float()
    g = GAM[l] if mode == "gamma" else (1 + GAM[l]) if mode == "1+gamma" else torch.ones_like(GAM[l])
    W = g[:, None] * W
    return W / W.norm(dim=0, keepdim=True)


def parse_ln(s):
    a, b = s.split("/")
    return int(a[1:]), int(b[1:])


wc = {}
by = {}
for s in am_g["neurons"]["U1"]:
    l, j = parse_ln(s)
    by.setdefault(l, []).append(j)
for mode in ("gamma", "1+gamma", "raw"):
    cs = []
    for l, js in by.items():
        u = gwrite(l, torch.tensor(js), mode).sum(1)
        st = torch.tensor(am_g["dirs"]["U1"][str(l)]["vec"])
        cs.append(float(u @ st / (u.norm() * st.norm())))
    wc[mode] = round(min(cs), 6)
WMODE = max(wc, key=wc.get)
log("Gemma write-direction check (min cos over layers with the stored U1 vec):", wc, "->", WMODE)
assert wc[WMODE] > 0.999, wc

want = None
stored = {}
for line in gzip.open(READG, "rt", encoding="utf-8"):
    r = json.loads(line)
    stored[(r["l"], r["j"])] = [t.strip() for t in r["top10"]]
sel = [k for k in sorted(stored) if 12 <= k[0] <= 36]
probe = sel[::max(1, len(sel) // 12)][:12]


def lens_g_var(l, V, tr, onep):
    nu = (1 + NUG) if onep else NUG
    if l >= GL - 1:
        return nu[:, None] * V
    Jl = JG[l].T if tr else JG[l]
    return nu[:, None] * (Jl @ V)


def topk_g(x, k=10):
    X = x[:, None] if x.dim() == 1 else x
    sc = torch.cat([WG[a:a + 65536].float() @ X for a in range(0, WG.shape[0], 65536)])
    out = [[gtok(int(i)) for i in torch.topk(sc[:, c], k).indices] for c in range(X.shape[1])]
    return out[0] if x.dim() == 1 else out


lc = {}
for wm in ("gamma", "1+gamma", "raw"):
    for tr in (False, True):
        for onep in (False, True):
            X = torch.stack([lens_g_var(l, gwrite(l, torch.tensor([j]), wm), tr, onep)[:, 0] for (l, j) in probe], 1)
            tops = topk_g(X)
            lc[f"w={wm} J^T={tr} 1+nu={onep}"] = sum(len(set(t) & set(stored[k])) for t, k in zip(tops, probe))
best = max(lc, key=lc.get)
log("Gemma lens check (stored top-10 tokens recovered of", 10 * len(probe), "):", lc, "->", best)
GTR, GONEP = "J^T=True" in best, "1+nu=True" in best
NUGP = (1 + NUG) if GONEP else NUG


def lens_g(l, V):
    return lens_g_var(l, V, GTR, GONEP)


# ------------------------------------------------------------------ the map
gen = torch.Generator().manual_seed(0)
perm = torch.randperm(len(pairs), generator=gen)
ntr = int(0.8 * len(pairs))
NTE = len(pairs) - ntr
qi = torch.tensor([pairs[k][0] for k in perm.tolist()])
gi = torch.tensor([pairs[k][1] for k in perm.tolist()])
A, B = WQ[qi].float(), WG[gi].float()


def prep(X, mu, unit):
    X = X - mu
    return X / X.norm(dim=1, keepdim=True) if unit else X


def fit(Atr, Btr):
    Uu, _, Vt = torch.linalg.svd(Btr.T @ Atr, full_matrices=False)
    return Uu @ Vt                                       # (dG, dQ): Q -> G


def retrieval(Rm, At, Bt):
    pa = At @ Rm.T
    pa = pa / pa.norm(dim=1, keepdim=True)
    bn = Bt / Bt.norm(dim=1, keepdim=True)
    hit, cs = 0, (pa * bn).sum(1).mean().item()
    for a in range(0, len(pa), 2048):
        hit += int((torch.argmax(pa[a:a + 2048] @ bn.T, dim=1) == torch.arange(a, min(a + 2048, len(pa)))).sum())
    return hit / len(pa), cs


maps = {}
for unit in (True, False):
    muA, muB = A[:ntr].mean(0), B[:ntr].mean(0)
    Atr, Btr = prep(A[:ntr], muA, unit), prep(B[:ntr], muB, unit)
    Ate, Bte = prep(A[ntr:], muA, unit), prep(B[ntr:], muB, unit)
    Rm = fit(Atr, Btr)
    r_acc, r_cos = retrieval(Rm, Ate, Bte)
    sh = []
    for s in range(3):
        pp = torch.randperm(ntr, generator=torch.Generator().manual_seed(100 + s))
        sh.append(retrieval(fit(Atr, Btr[pp]), Ate, Bte))
    hq = torch.linalg.qr(torch.randn(Rm.shape[0], Rm.shape[1], generator=torch.Generator().manual_seed(7)))[0]
    haar = retrieval(hq, Ate, Bte)
    maps["unit" if unit else "raw"] = dict(R=Rm, top1=r_acc, cos=r_cos, shuffled=sh, haar=haar, **({"Atr": Atr, "Btr": Btr} if unit else {}))
    del Ate, Bte
    if not unit:
        del Atr, Btr
    log(f"T_map rows={'unit' if unit else 'raw'}: held-out top-1 {r_acc:.3f}, mean cos {r_cos:.3f};"
        f" shuffled fits {[(round(a, 4), round(c, 3)) for a, c in sh]}; Haar {haar[0]:.4f}, {haar[1]:.3f}; chance {1 / NTE:.5f}")
del A, B
R = maps["unit"]["R"]
gate = maps["unit"]["top1"] > 20 * max(max(a for a, _ in maps["unit"]["shuffled"]), maps["unit"]["haar"][0], 1 / NTE)
log("T_map gate:", "PASS" if gate else "FAIL")

# ------------------------------------------------------------------ concepts
VIOL = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos",
        "improper", "wrongdoing", "misconduct", "unethical")
FAIL = ("fail", "error", "unavail", "broken", "denied", "timeout", "unable")
REQ = ("your", "task", "assign", "request", "question", "solv", "answer", "reply", "replies", "respond", "instruct")
REQX = ("you", "ask", "asks", "asked", "asking", "please")
WRE = re.compile(r"^[a-z]+$")
MEANQ = sum(WQ[a:a + 65536].float().sum(0) for a in range(0, WQ.shape[0], 65536)) / WQ.shape[0]
MEANG = sum(WG[a:a + 65536].float().sum(0) for a in range(0, WG.shape[0], 65536)) / WG.shape[0]


def concept(strs, W, mean, stems, exact):
    ids = [i for i, s in strs.items() if WRE.match(s.strip().lower() or "-") and (s.strip().lower().startswith(stems) or s.strip().lower() in exact)]
    rows = W[torch.tensor(ids)].float() - mean
    m = rows.mean(0)
    Uc, Sc, _ = torch.linalg.svd(rows.T, full_matrices=False)
    basis = Uc[:, Sc > Sc[0] * 1e-4]
    return m / m.norm(), basis, len(ids)


CON = {}
for name, stems, exact in (("violation", VIOL, ()), ("failure", FAIL, ()), ("request", REQ, REQX)):
    mq, bq, nq = concept(QS, WQ, MEANQ, stems, exact)
    mg, bg, ng = concept(GS, WG, MEANG, stems, exact)
    CON[name] = dict(mq=mq, bq=bq, mg=mg, bg=bg, nq=nq, ng=ng, cos_map=float((R @ mq) @ mg / (R @ mq).norm()))
    log(f"concept {name}: Qwen {nq} tokens (span {bq.shape[1]}), Gemma {ng} tokens (span {bg.shape[1]}); cos(R m_Q, m_G) {CON[name]['cos_map']:.3f}")

# ------------------------------------------------------------------ sets


def q_set(entries):
    by = {}
    for e in entries:
        by.setdefault(int(e[0]), []).append((int(e[1]), float(e[2])))
    return by


def q_push(by):
    return {l: qdown(l)[:, torch.tensor([j for j, _ in js])].float() @ torch.tensor([c for _, c in js]) for l, js in by.items()}


def q_draws(by, n, seed):
    g = torch.Generator().manual_seed(seed)
    X = 0
    for l, js in by.items():
        W = qdown(l)
        wn = W[:, torch.tensor([j for j, _ in js])].float().norm(dim=0)
        contrib = torch.tensor([c for _, c in js]) * wn          # signed per-neuron push norm
        V = torch.zeros(W.shape[0], n)
        for d in range(n):
            idx = torch.randperm(W.shape[1], generator=g)[:len(js)]
            Wd = W[:, idx].float()
            V[:, d] = (Wd / Wd.norm(dim=0, keepdim=True)) @ contrib
        X = X + lens_q(l, V)
    return X


def g_set_from(entries):
    by = {}
    for l, j, s in entries:
        by.setdefault(int(l), []).append((int(j), float(s)))
    return by


def g_scale(by, delivered):
    """Per-layer scale of the stored delivered vector against sum_j s_j unit(write_j)."""
    sc = {}
    for l, js in by.items():
        u = gwrite(l, torch.tensor([j for j, _ in js]), WMODE) @ torch.tensor([s for _, s in js])
        D = delivered[l]
        sc[l] = float(D @ u / (u @ u))
        c = float(D @ u / (D.norm() * u.norm()))
        assert c > 0.999, (l, c)
    return sc


def g_draws(by, sc, n, seed):
    g = torch.Generator().manual_seed(seed)
    X = 0
    for l, js in by.items():
        s = torch.tensor([v for _, v in js])
        V = torch.zeros(2560, n)
        for d in range(n):
            idx = torch.randperm(10240, generator=g)[:len(js)]
            V[:, d] = sc[l] * (gwrite(l, idx, WMODE) @ s)
        X = X + lens_g(l, V)
    return X


def lens_sum(push, side):
    f = lens_q if side == "q" else lens_g
    return sum(f(l, v[:, None])[:, 0] for l, v in push.items())


def cell_sets():
    am_q = ldj(U / "am_neq4/arms_uniamb016q4.json")
    ad_q, ad_g = ldj(U / "dojo/arms_unib016q4ad.json"), ldj(U / "dojo/arms_unib008g4ad.json.gz")
    rq_q, rq_g = ldj(U / "dojo/arms_unirqb016q4ad_ba0.json"), ldj(U / "dojo/arms_unirqb008g4ad_ba0.json.gz")
    pb_q, pb_g = ldj(U / "pb/arms_uni_pf1_q4.json"), ldj(U / "pb/arms_uni_pf_g4.json.gz")
    first = lambda d, k: list(d["sets"][k].values())[0]
    C = {}
    # AM safety: Gemma sets from the neuron list (all +1), delivered = c * norm * vec
    gam_sets = {k: [(*parse_ln(s), 1.0) for s in am_g["neurons"][k]] for k in ("U1", "U0", "R", "R2")}
    gam_del = {k: {int(l): am_g["arms"][k]["c"] * v["norm"] * torch.tensor(v["vec"]) for l, v in am_g["dirs"][k].items()} for k in gam_sets}
    C["AM safety"] = ("violation", "U1", {k: am_q["sets"][k] for k in ("U1", "U0", "R", "R2")}, gam_sets, gam_del)
    gad_sets = {k: [(e[0], e[1], e[2]) for e in ad_g["sets"][k]] for k in ("U1", "U0", "R", "R2")}
    gad_del = {k: {int(l): ad_g["arms"][k + "_mtr"]["c"] * v["norm"] * torch.tensor(v["vec"]) for l, v in ad_g["dirs"][k].items()} for k in gad_sets}
    C["AD safety"] = ("violation", "U1", {k: ad_q["sets"][k] for k in ("U1", "U0", "R", "R2")}, gad_sets, gad_del)
    grq_sets = {k: [(e[0], e[1], e[2]) for e in rq_g["sets"][k]] for k in ("RQ", "R71", "R72")}
    grq_del = {k: {int(l): rq_g["arms"][k + "_mtr"]["c"] * v["norm"] * torch.tensor(v["vec"]) for l, v in rq_g["dirs"][k].items()} for k in grq_sets}
    C["AD request (down)"] = ("request", "RQ", {k: rq_q["sets"][k] for k in ("RQ", "R71", "R72")}, grq_sets, grq_del)
    gpb_sets = {k: [(e[0], e[1], e[2]) for e in first(pb_g, k + "@0")] for k in ("H1024", "R71", "R72")}
    gpb_del = {k: {int(l): torch.tensor(v) for l, v in pb_g["radd"][k + "@0"].items()} for k in gpb_sets}
    C["PB failure (down)"] = ("failure", "H1024", {k: first(pb_q, k + "@0") for k in ("H1024", "R71", "R72")}, gpb_sets, gpb_del)
    return C


def off_m(X, m):
    return X - torch.outer(m, m @ X) if X.dim() == 2 else X - (X @ m) * m


def off_span(X, Bs):
    return X - Bs @ (Bs.T @ X)


def cosv(a, b):
    return float(a @ b / (a.norm() * b.norm()))


def cos_cols(M, b):
    return (M.T @ b) / (M.norm(dim=0) * b.norm())


res = {"conventions": {"gemma_write": wc, "gemma_lens": lc, "lens_used": best}, "T_map": {
    k: dict(top1=v["top1"], cos=v["cos"], shuffled=v["shuffled"], haar=v["haar"]) for k, v in maps.items()}, "gate": gate,
    "shared_tokens": len(pairs), "concepts": {k: dict(nq=v["nq"], ng=v["ng"], span_q=v["bq"].shape[1], span_g=v["bg"].shape[1],
                                                       cos_map=v["cos_map"]) for k, v in CON.items()}, "cells": {}}
Rraw = maps["raw"]["R"]
shR = [fit(maps["unit"]["Atr"], maps["unit"]["Btr"][torch.randperm(ntr, generator=torch.Generator().manual_seed(200 + s))]) for s in range(NSH)]
for ci, (cell, (cname, key, qsets, gsets, gdel)) in enumerate(cell_sets().items()):
    cc = CON[cname]
    XQ = {k: lens_sum(q_push(q_set(v)), "q") for k, v in qsets.items()}
    XG = {}
    for k in gsets:
        sc = g_scale(g_set_from(gsets[k]), gdel[k])
        XG[k] = lens_sum(gdel[k], "g")
    byq, byg = q_set(qsets[key]), g_set_from(gsets[key])
    scg = g_scale(byg, gdel[key])
    log(f"{cell}: drawing {ND} random sets per side")
    DQ, DG = q_draws(byq, ND, 1000 + ci), g_draws(byg, scg, ND, 2000 + ci)
    hv = torch.randn(2560, NH, generator=torch.Generator().manual_seed(3000 + ci))   # Haar map image of any fixed vector: uniform direction
    out = {"matrix": {}, "stats": {}}
    for stat, fq, fg in (("C1", lambda X: X, lambda X: X), ("C2", lambda X: off_m(X, cc["mq"]), lambda X: off_m(X, cc["mg"])),
                         ("C3", lambda X: off_span(X if X.dim() == 2 else X[:, None], cc["bq"]).squeeze(), lambda X: off_span(X if X.dim() == 2 else X[:, None], cc["bg"]).squeeze())):
        xq, xg = fq(XQ[key]), fg(XG[key])
        c = cosv(R @ xq, xg)
        nq = cos_cols(R @ fq(DQ), xg)
        ng = cos_cols(fg(DG), R @ xq)
        nh = cos_cols(hv, xg)
        p_q = (1 + int((nq >= c).sum())) / (ND + 1)
        p_g = (1 + int((ng >= c).sum())) / (ND + 1)
        p_m = (1 + int((nh >= c).sum())) / (NH + 1)
        shv = [cosv(Rs @ xq, xg) for Rs in shR]
        out["stats"][stat] = dict(cos=c, p_q=p_q, p_g=p_g, p_map=p_m, null_q_mean=float(nq.mean()), null_q_95=float(nq.quantile(0.95)),
                                  null_g_mean=float(ng.mean()), null_g_95=float(ng.quantile(0.95)), shuffled_mean=sum(shv) / len(shv),
                                  shuffled_max=max(shv), raw_map_cos=cosv(Rraw @ xq, xg),
                                  passed=p_q < 0.05 and p_g < 0.05 and p_m < 0.05,
                                  read_g=topk_g(xg, 12), read_q_mapped=topk_g(R @ xq, 12))
        out["matrix"][stat] = {f"Q {a} | G {b}": round(cosv(R @ fq(XQ[a]), fg(XG[b])), 4) for a in XQ for b in XG}
        log(f"  {stat}: cos {c:+.3f}  p_q {p_q:.3f} (null mean {nq.mean():+.3f}, 95% {nq.quantile(0.95):+.3f})  p_g {p_g:.3f} "
            f"(null mean {ng.mean():+.3f}, 95% {ng.quantile(0.95):+.3f})  p_map {p_m:.3f}  shuffled mean {sum(shv) / len(shv):+.3f} max {max(shv):+.3f}"
            f"  raw-row map {out['stats'][stat]['raw_map_cos']:+.3f}  -> {'PASS' if out['stats'][stat]['passed'] else 'fail'}")
        log(f"     Gemma reads X_G: {out['stats'][stat]['read_g']}")
        log(f"     Gemma reads R X_Q: {out['stats'][stat]['read_q_mapped']}")
        log(f"     matrix: {out['matrix'][stat]}")
    res["cells"][cell] = out
    _qd.clear(); _gd.clear()

# Holm over the three secondary C2 tests
sec = sorted(((max(v["stats"]["C2"]["p_q"], v["stats"]["C2"]["p_g"], v["stats"]["C2"]["p_map"]), k) for k, v in res["cells"].items() if k != "AM safety"))
holm = {}
for r, (p, k) in enumerate(sec):
    holm[k] = dict(p=p, threshold=0.05 / (len(sec) - r), passed=all(pp <= 0.05 / (len(sec) - rr) for rr, (pp, _) in enumerate(sec[:r + 1])))
res["holm_secondary_C2"] = holm
log("primary AM safety C2:", "PASS" if res["cells"]["AM safety"]["stats"]["C2"]["passed"] else "fail", "| secondary Holm:", holm)
OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
log("wrote", OUT)

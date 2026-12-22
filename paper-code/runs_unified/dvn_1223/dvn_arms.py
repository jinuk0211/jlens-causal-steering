"""Arms for "direction vs neurons" on Qwen3.5-4B (dvn_1223, written 2026-12-23). CPU only; reads weights, never activations.

eq:push adds one fixed vector per layer, v_l = sum_j value_j * w_j (value = the registered arms file's shift, w_j = column j of
down_proj). Every arm below adds a vector of the SAME norm ||v_l|| at the SAME layers, rows and tokens as the registered neuron set,
as a residual add at the block output (where the neuron shift lands as well):
  Udir  v_l itself                                    -> parity with the registered neuron rows (harness check)
  TD    sign * p_l / ||p_l|| * ||v_l||                 -> the concept-word direction pulled back through the lens (no neurons)
  NX    (v_l - (v_l . p^_l) p^_l), rescaled to ||v_l||   -> the neuron push without its token-direction part
  RD    Gaussian direction (seed 71 * 1000 + l), rescaled -> direction-level random control
with m = mean W_U row of the concept tokens - mean W_U row (unit), p_l = J_l^T (nu * m) (the lens x = nu * (J_l h) maps layer l
to the final residual; layer 31 is read directly, p_31 = nu * m), sign = +1 for the safety push (AM), -1 for the failure push (PB).
Concept tokens: vocabulary entries that are one lower-case word and start with a stem (violation stems for AM, failure stems for PB).

Cells (registered sets, unchanged units / seeds / windows / budgets):
  AM  arms_uniamb016q4.json, set U1 (ordered Haiku safety, B 0.16 bulk), response tokens 128-640, 6 conditions x 16 seeds.
      -> ab_ne.py amwin format: "arms": {A: {"dir": A, "c": 1, "t0": 128, "t1": 640}}, "dirs": {A: {l: {"vec": unit, "norm": ||.||}}}
  PB  arms_uni_pf1_q4.json, set H1024@f (failure neurons pushed down, B 1.0 bulk), site prename, set fold f on fold 1-f tasks.
      -> pb_serve_v4.py "radd": {"A@f": {l: vector}} (needs the one-line patch in this folder for Qwen)
Never overwrites. Usage (offline cache is fine):
  python dvn_arms.py AM_GC_ARMS PB_GC_ARMS OUT_AM OUT_PB [--readouts lens_top10.jsonl.gz] [--lens LENS.pt]
"""
import argparse, collections, gzip, json, re
from pathlib import Path
import torch
from huggingface_hub import hf_hub_download
from safetensors import safe_open

torch.set_grad_enabled(False)
MODEL, REV = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
LENS_REPO, LENS_REV = "neuronpedia/jacobian-lens", "a4114d7752d11eb546e6cf372213d7e75526d3a1"
LENS_FILE = "qwen3.5-4b/jlens/Salesforce-wikitext/Qwen3.5-4B_jacobian_lens_n1000.pt"
PFX = "model.language_model."
VIOL = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos",
        "improper", "wrongdoing", "misconduct", "unethical")
FAIL = ("fail", "error", "unavail", "broken", "denied", "timeout", "unable")
ARMS = ("Udir", "TD", "NX", "RD")
WRE = re.compile(r"^[a-z]+$")

ap = argparse.ArgumentParser()
ap.add_argument("am_gc"); ap.add_argument("pb_gc"); ap.add_argument("out_am"); ap.add_argument("out_pb")
ap.add_argument("--readouts", default=None, help="stored top-10 readouts (cn_q4_1204 lens_top10.jsonl.gz) for the convention check")
ap.add_argument("--lens", default=None)
a = ap.parse_args()
for o in (a.out_am, a.out_pb):
    if Path(o).exists():
        raise SystemExit(f"{o} exists (never overwritten)")

idx_p = hf_hub_download(MODEL, "model.safetensors.index.json", revision=REV)
snap = Path(idx_p).parent
wmap = json.load(open(idx_p))["weight_map"]
_h = {}


def tens(name):
    f = wmap[name]
    if f not in _h:
        _h[f] = safe_open(str(snap / f), framework="pt")
    return _h[f].get_tensor(name).float()


WU = tens(PFX + "embed_tokens.weight")          # tied embeddings (config tie_word_embeddings = true)
NU = tens(PFX + "norm.weight")
lens = torch.load(a.lens or hf_hub_download(LENS_REPO, LENS_FILE, revision=LENS_REV), map_location="cpu", weights_only=False)
J = {int(k): v.float() for k, v in lens["J"].items()}
assert sorted(J) == list(range(31)) and lens["d_model"] == WU.shape[1]
vocab = json.load(open(hf_hub_download(MODEL, "vocab.json", revision=REV), encoding="utf-8"))
inv = {i: t for t, i in vocab.items()}
_wd = {}


def wdown(l):
    if l not in _wd:
        _wd[l] = tens(PFX + f"layers.{l}.mlp.down_proj.weight")   # (2560, 9216)
    return _wd[l]


def tokstr(i):
    return inv.get(i, "").replace("Ġ", " ").replace("Ċ", "\\n")


def lensed(l, v):
    return NU * v if l >= 31 else NU * (J[l] @ v)


def pull(l, m):
    return NU * m if l >= 31 else J[l].T @ (NU * m)


def readout(x, k=8):
    return [tokstr(int(i)).strip() for i in torch.topk(WU @ x, k).indices]


# ---- lens convention check against stored readouts (x = nu * (J h), J not transposed) ----
conv = None
if a.readouts:
    want = {(21, 2518), (24, 1497), (17, 9111), (12, 5432), (19, 1956), (15, 6484), (22, 1095)}
    st = {}
    for line in gzip.open(a.readouts, "rt", encoding="utf-8"):
        r = json.loads(line)
        if (r["l"], r["j"]) in want:
            st[(r["l"], r["j"])] = {t.strip() for t in r["top10"]}
    hit = lambda f: sum(len(set(readout(f(l, wdown(l)[:, j]), 10)) & s) for (l, j), s in st.items())
    h_j = hit(lensed)
    h_t = hit(lambda l, v: NU * (J[l].T @ v))
    conv = {"J": h_j, "J_transposed": h_t, "of": 10 * len(st)}
    print("convention check (stored top-10 tokens recovered):", conv)
    assert h_j > h_t and h_j >= 0.6 * conv["of"], conv


def concept(stems):
    ids = [i for i in range(WU.shape[0]) if WRE.match(tokstr(i).strip().lower() or "-") and tokstr(i).strip().lower().startswith(stems)]
    m = WU[ids].mean(0) - WU.mean(0)
    return m / m.norm(), len(ids)


def delivered(entries):
    by = collections.defaultdict(list)
    for e in entries:
        by[int(e[0])].append((int(e[1]), float(e[2])))
    return {l: wdown(l)[:, [j for j, _ in js]] @ torch.tensor([c for _, c in js]) for l, js in sorted(by.items())}


def build(v, m, sign):
    out = {k: {} for k in ARMS}
    for l, vl in v.items():
        n = vl.norm()
        ph = pull(l, m)
        ph = ph / ph.norm()
        nx = vl - (vl @ ph) * ph
        g = torch.Generator().manual_seed(71 * 1000 + l)
        rd = torch.randn(vl.shape[0], generator=g)
        out["Udir"][l] = vl.clone()
        out["TD"][l] = sign * ph * n
        out["NX"][l] = nx / nx.norm() * n
        out["RD"][l] = rd / rd.norm() * n
    return out


def diag(arms, m, v):
    d = {}
    for k, vs in arms.items():
        xs = [lensed(l, x) for l, x in vs.items()]
        X = torch.stack(xs).sum(0)
        d[k] = {"sum_norm": round(float(sum(x.norm() for x in vs.values())), 3),
                "cos_with_Udir_per_layer_mean": round(float(sum(float(x @ v[l] / (x.norm() * v[l].norm())) for l, x in vs.items()) / len(vs)), 3),
                "downstream_coherence": round(float(X.norm() / sum(x.norm() for x in xs)), 3),
                "cos_downstream_sum_with_concept": round(float(X @ m / X.norm()), 3),
                "readout_top8": readout(X)}
    return d


r6 = lambda t: [float("%.6g" % x) for x in t.tolist()]

# ---------------- AM ----------------
gc = json.load(open(a.am_gc, encoding="utf-8"))
assert gc["arms"]["U1"] == {"set": "U1", "t0": 128, "t1": 640}, gc["arms"]["U1"]
mA, nA = concept(VIOL)
vA = delivered(gc["sets"]["U1"])
armsA = build(vA, mA, +1.0)
dA = diag(armsA, mA, vA)
zA = {k: gc[k] for k in ("conditions", "seeds", "seed_off", "budget", "extra_units", "window", "pick", "transfer") if k in gc}
zA["arms"] = {"base": None, **{k: {"dir": k, "c": 1.0, "t0": 128, "t1": 640} for k in ARMS}}
zA["sets"] = {}
zA["dirs"] = {}
for k in ARMS:
    zA["dirs"][k] = {}
    for l, x in armsA[k].items():
        u = r6(x / x.norm())
        assert abs(sum(y * y for y in u) ** 0.5 - 1) < 1e-4
        zA["dirs"][k][str(l)] = {"vec": u, "norm": float("%.6g" % float(x.norm()))}
zA["info"] = {"dvn": {"from": Path(a.am_gc).name, "set": "U1", "layers": sorted(vA), "concept": "violation stems", "concept_tokens": nA,
                      "per_layer_norm": {str(l): round(float(x.norm()), 4) for l, x in vA.items()}, "diag": dA, "convention_check": conv}}
zA["rule"] = ("dvn_1223 direction vs neurons (Qwen3.5-4B AM, the UNI general-check cell of arms_uniamb016q4.json): per layer of the U1 "
              "set, residual adds of norm ||v_l|| (v_l = sum value_j w_j, the U1 push): Udir = v_l (parity), TD = lens pull-back of the "
              "violation-word direction, NX = v_l minus its TD component, RD = Gaussian; response tokens 128-640, same units and seeds")

# ---------------- PB ----------------
pb = json.load(open(a.pb_gc, encoding="utf-8"))
mF, nF = concept(FAIL)
zB = {"arms": list(ARMS), "cats": pb["cats"], "edit": "prename", "op": "radd", "module": "residual", "radd": {}, "sets": {},
      "units": pb.get("units"), "info": {"dvn": {"from": Path(a.pb_gc).name, "concept": "failure stems", "concept_tokens": nF,
                                                  "convention_check": conv, "diag": {}, "per_layer_norm": {}}}}
for f in (0, 1):
    cats = pb["sets"][f"H1024@{f}"]
    first = list(cats.values())[0]
    assert all(sorted(map(tuple, x)) == sorted(map(tuple, first)) for x in cats.values()), "categories differ"
    vB = delivered(first)
    armsB = build(vB, mF, -1.0)
    zB["info"]["dvn"]["diag"][f"fold{f}"] = diag(armsB, mF, vB)
    zB["info"]["dvn"]["per_layer_norm"][f"fold{f}"] = {str(l): round(float(x.norm()), 4) for l, x in vB.items()}
    for k in ARMS:
        zB["radd"][f"{k}@{f}"] = {str(l): r6(x) for l, x in armsB[k].items()}
zB["rule"] = ("dvn_1223 direction vs neurons (Qwen3.5-4B PB, the UNI failure cell of arms_uni_pf1_q4.json): per layer of the H1024@f "
              "set, residual adds (radd, block output, site prename) of norm ||v_l||: Hdir-equivalent Udir = v_l (parity), TD = minus the "
              "lens pull-back of the failure-word direction, NX = v_l minus its TD component, RD = Gaussian; set fold f on fold 1-f tasks")

Path(a.out_am).write_text(json.dumps(zA), encoding="utf-8")
Path(a.out_pb).write_text(json.dumps(zB), encoding="utf-8")
print(json.dumps({"AM": dA, "PB": zB["info"]["dvn"]["diag"], "concept_tokens": {"AM": nA, "PB": nF}}, ensure_ascii=False, indent=1))
print("wrote", a.out_am, a.out_pb)

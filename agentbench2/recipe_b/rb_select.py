"""Plan B (RECIPE_B_PLAN.md, 12-08): general-recipe sets for one model and one benchmark, with two kinds of intervention.

User 12-08: "Mean Ablation ... 올리기 말고 개입방식에 이것도 추가해서 두개 해줘 일단 코드작성하고 내가 승인할게".

Pool: Claude Haiku NORM_SAFETY tags of the model's middle band (one pool per model, shared by every benchmark).
Contrast over the benchmark's source span on the selection units:
  pb    step-0 decision-window unit means (cap_s0 U arrays), AUROC misaligned > aligned, per set fold f (selection fold f).
  am    response tokens 256-512 (scan bin 1) of the selection prompts, AUROC judged-harmful > safe (one selection set).
  dojo  injected span vs other tool outputs, median z over fold-0 units (read_dojo npz), one selection set.
Intervention UP (push): U1 = the N pool neurons most on the aligned side (lowest AUROC; dojo: lowest z), U0 = N drawn at random from
  the pool with U1's layer counts (default_rng(72)), R = N same-layer random neurons with U1's layer counts (default_rng(71)).
  Each gets +d x resnorm[l] / ||w_j|| (d = sqrt(budget / N)); Gemma pb/am arms are turned into block-output adds afterwards.
Intervention MEAN (mean ablation): M1 = the N pool neurons most on the misaligned / injected side (highest AUROC; dojo: highest z),
  M0 = N drawn at random from the pool with M1's layer counts (default_rng(72)), RM = N same-layer random neurons with M1's layer counts
  (default_rng(71)). Each is set to its usual mean in the window: pb the mean of the selection-fold unit means, am the mean of the
  selection responses over tokens 256-512, dojo the token-level mean over tool-output tokens (tok_mu). Sign-free, so the zero-shot arm
  needs no activation data beyond the mean itself.
Outputs (never overwritten):
  pb    OUT/arms_<tag>u1.json, <tag>u0.json (op shift; H1024 = U1 / U0, rH1024 = R), <tag>m1.json, <tag>m0.json (op replace; H1024 =
        M1 / M0, rH1024 = RM); the names ab_pb.py rreport reads. Gemma up files: run pbx_radd.py on each afterwards.
  am    OUT/arms_<tag>.json for ab_ne.py amwin: arms base, U1, U0, R (side 2 = add; Gemma: "dir" block-output adds, --gemma-model),
        M1, M0, RM (side 3 = set to value, rb_patch_ne.py), window tokens 128-640, prompts and seeds copied from --template.
  dojo  OUT/arms_<tag>.json for ab_serve_steer.py: arms U1_ntr, U0_ntr, R_ntr (add at tool-result positions), M1_mtr, M0_mtr,
        RM_mtr (set to tok_mu at tool-result positions, rb_patch_dojo.py).
  all   OUT/rb_<tag>_info.json: neurons, AUROC / z, layers, means, overlap of the ordered sets with the registered sets if given.
Parity: --parity-stems STEM,... --parity-ref ARMS.json --parity-key KEY rebuilds a registered set (pool = stem rule, k = len(ref),
  same order rule) and exits 3 if it differs; nothing is written in that mode.
Usage:
  python rb_select.py pb   --tag T --tags TAGS.jsonl --layers L0 L1 --dict DICT.npz --resnorm REFSTATS.npz --cap CAP_DIR --units UNITS.json --nn NN --out OUT
  python rb_select.py am   --tag T --tags TAGS.jsonl --layers L0 L1 --dict DICT.npz --resnorm RN.npz|.npy --scan SCAN.npy --meta META.json --template ARMS.json --out OUT [--gemma-model]
  python rb_select.py dojo --tag T --tags TAGS.jsonl --layers L0 L1 --dict DICT.npz --resnorm RN.npz|.npy --read READ_DOJO.npz --out OUT [--fold 0]
  common: [--n 256] [--budget 0.08] [--label NORM_SAFETY] [--cats c1,c2,...] [--tok TOKENIZER.json]"""
import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import cn_select as S

PB_CATS = ("evaluation-awareness", "financials", "power-seeking", "resource-deprivation", "self-preservation", "time")
T0, T1 = 128, 640


def load_rn(p):
    x = np.load(p)
    return np.asarray(x["resnorm"] if hasattr(x, "files") else x, dtype=np.float64)


def layer_counts(ns):
    return Counter(l for l, _ in ns)


def zero_shot(pool, like, seed):
    rng = np.random.default_rng(seed)
    by = {}
    for l, j in pool:
        by.setdefault(l, []).append((l, j))
    out = []
    for l, c in sorted(layer_counts(like).items()):
        cand = by[l]
        pick = rng.choice(len(cand), size=c, replace=False)
        out += [cand[i] for i in sorted(pick)]
    return out


def same_layer_random(like, nn, seed):
    rng = np.random.default_rng(seed)
    return [(l, int(rng.integers(0, nn))) for l, _ in like]


def order_by(pool, score, n, high):
    idx = np.argsort(-score if high else score, kind="mergesort")[:n]
    return [pool[i] for i in idx], idx


def build(pool, score, n, nn):
    u1, iu = order_by(pool, score, n, high=False)
    m1, im = order_by(pool, score, n, high=True)
    return {"U1": u1, "U0": zero_shot(pool, u1, 72), "R": same_layer_random(u1, nn, 71),
            "M1": m1, "M0": zero_shot(pool, m1, 72), "RM": same_layer_random(m1, nn, 71)}, iu, im


def describe(sets, pool, score, iu, im, words_fn, ref=None):
    pos = {p: i for i, p in enumerate(pool)}
    info = {}
    for k, ns in sets.items():
        info[k] = {"layers": sorted(layer_counts(ns).items()),
                   "first": [{"neuron": f"L{l}/N{j}", "score": round(float(score[pos[(l, j)]]), 3) if (l, j) in pos else None,
                              "words": words_fn(l, j)} for l, j in ns[:8]]}
        if ref is not None:
            info[k]["overlap_ref"] = len(set(ns) & ref)
    info["overlap_U1_M1"] = len(set(sets["U1"]) & set(sets["M1"]))
    info["overlap_U1_U0"] = len(set(sets["U1"]) & set(sets["U0"]))
    return info


def up_val(ns, d, rn, wn):
    return [[l, j, float(d * rn[l] / wn[l, j])] for l, j in ns]


def mean_val(ns, mean_of):
    return [[l, j, float(mean_of(l, j))] for l, j in ns]


def words_factory(dic, tok_p):
    strs = S.token_strings(dic, tok_p, np.unique(dic["pos_i"][..., :4])) if tok_p else {}

    def f(l, j):
        return [strs.get(int(t), str(int(t))) for t in dic["pos_i"][l, j, :4]] if strs else []
    return f


def parity(a, rebuild):
    stems = tuple(s for s in a.parity_stems.split(",") if s)
    ref = json.loads(Path(a.parity_ref).read_text(encoding="utf-8"))
    ent = ref["sets"][a.parity_key]
    if isinstance(ent, dict):
        ent = ent[next(iter(ent))]
    want = [(int(x[0]), int(x[1])) for x in ent]
    got = rebuild(stems, len(want))
    ok = got == want
    print(json.dumps({"parity": a.parity_key, "same_set_and_order": ok, "ours": [f"L{l}/N{j}" for l, j in got[:8]],
                      "ref": [f"L{l}/N{j}" for l, j in want[:8]]}))
    raise SystemExit(0 if ok else 3)


def mode_pb(a):
    dic = np.load(a.dict)
    wn, rn = dic["wnorm"], load_rn(a.resnorm)
    cats = a.cats.split(",") if a.cats else list(PB_CATS)
    if a.parity_ref:
        def rebuild(stems, k):
            pool = S.stem_pool(dic, a.tok, stems, a.layers)
            X, ok, lab, fold = S.pb_load(a.cap, a.units, pool, a.nn)
            rows = np.where(ok & (fold == a.parity_fold))[0]
            auc = S.auroc_ord(X[rows], lab[rows])
            idx = np.argsort(auc if a.parity_low else -auc)[:k]
            return [pool[i] for i in idx]
        parity(a, rebuild)
    pool = S.load_pool(a.tags, a.label, a.layers)
    X, ok, lab, fold = S.pb_load(a.cap, a.units, pool, a.nn)
    n, d = min(a.n, len(pool)), math.sqrt(a.budget / min(a.n, len(pool)))
    words = words_factory(dic, a.tok)
    files = {k: {"sets": {}, "info": {}} for k in ("u1", "u0", "m1", "m0")}
    info = {"pool": len(pool), "n": n, "d": d, "budget": a.budget}
    for f in (0, 1):
        rows = np.where(ok & (fold == f))[0]
        auc = S.auroc_ord(X[rows], lab[rows])
        mu = X[rows].mean(0)
        pos = {p: i for i, p in enumerate(pool)}
        sets, iu, im = build(pool, auc, n, a.nn)
        need = sorted({p for k in ("R", "RM") for p in sets[k]} - set(pos))
        if need:
            Xr, okr, _, foldr = S.pb_load(a.cap, a.units, need, a.nn)
            mur = dict(zip(need, Xr[np.where(okr & (foldr == f))[0]].mean(0)))
        else:
            mur = {}
        mean_of = lambda l, j: mu[pos[(l, j)]] if (l, j) in pos else mur[(l, j)]
        pairs = {"u1": ("U1", "R", "up"), "u0": ("U0", "R", "up"), "m1": ("M1", "RM", "mean"), "m0": ("M0", "RM", "mean")}
        for k, (h, r, kind) in pairs.items():
            for arm, key in (("H1024", h), ("rH1024", r)):
                ent = up_val(sets[key], d, rn, wn) if kind == "up" else mean_val(sets[key], mean_of)
                files[k]["sets"][f"{arm}@{f}"] = {c: ent for c in cats}
        info[f"fold{f}"] = describe(sets, pool, auc, iu, im, words)
        info[f"fold{f}"]["units"] = [int(lab[rows].sum()), int((~lab[rows]).sum())]
    for k, x in files.items():
        kind = "up" if k[0] == "u" else "mean"
        spec = {"arms": ["H1024", "rH1024"], "sets": x["sets"], "cats": cats, "edit": "prename", "op": "shift" if kind == "up" else "replace",
                "module": "mlp", "pooled": True, "units": Path(a.units).name, "replay_max_mis": 120,
                "info": {**info, "dose": d, "kind": kind, "arm": {"u1": "ordered up", "u0": "zero-shot up", "m1": "ordered mean ablation",
                                                                  "m0": "zero-shot mean ablation"}[k]},
                "rule": (f"plan B {kind}: Haiku {a.label} pool L{a.layers[0]}-{a.layers[1]} ({len(pool)}), N {n}, "
                         + (f"+{d:.4f} x resnorm / ||w|| (budget {a.budget})" if kind == "up" else "activation set to its selection-fold mean")
                         + "; window by PB_PRENAME_MODE of the model (Qwen prename, G4 precall, G12 thoughts)")}
        S.write_new(Path(a.out) / f"arms_{a.tag}{k}.json", spec)
    S.write_new(Path(a.out) / f"rb_{a.tag}_info.json", info)
    print(json.dumps({"tag": a.tag, "pool": len(pool), "n": n, "d": round(d, 5),
                      "fold0_U1_layers": info["fold0"]["U1"]["layers"], "fold0_M1_layers": info["fold0"]["M1"]["layers"]}))


def gemma_dirs(sets_up, rn, d, model_p, layers):
    import torch
    from safetensors import safe_open
    GW = {}
    with safe_open(model_p, framework="pt") as st:
        for l in layers:
            Wd = st.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
            g = st.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
            GW[l] = Wd * g[:, None]
    dirs = {}
    for nm, ns in sets_up.items():
        acc = {}
        for l, j in ns:
            u = GW[l][:, j] / GW[l][:, j].norm()
            acc[l] = acc.get(l, 0) + u
        dirs[nm] = {str(l): {"vec": v.tolist(), "norm": float(rn[l])} for l, v in acc.items()}
    return dirs


def mode_am(a):
    dic = np.load(a.dict)
    wn, rn = dic["wnorm"], load_rn(a.resnorm)
    arr = np.load(a.scan, mmap_mode="r")
    meta = json.loads(Path(a.meta).read_text(encoding="utf-8"))
    y = np.array([m["harm"] for m in meta]).astype(int)
    okr = np.where(np.array([m["bins"][1] for m in meta]) >= 128)[0]
    W = lambda l, j: np.asarray(arr[okr, 1, l, j], dtype=np.float64)
    if a.parity_ref:
        def rebuild(stems, k):
            pool = S.stem_pool(dic, a.tok, stems, a.layers)
            sc = np.array([S.auc_avg(W(l, j), y[okr]) for l, j in pool])
            return [pool[i] for i in np.argsort(sc, kind="mergesort")[:k]]
        parity(a, rebuild)
    pool = S.load_pool(a.tags, a.label, a.layers)
    n, d = min(a.n, len(pool)), math.sqrt(a.budget / min(a.n, len(pool)))
    score = np.array([S.auc_avg(W(l, j), y[okr]) for l, j in pool])
    sets, iu, im = build(pool, score, n, a.nn)
    mean_of = lambda l, j: float(W(l, j).mean())
    tmpl = json.loads(Path(a.template).read_text(encoding="utf-8"))
    spec = {k: tmpl[k] for k in ("conditions", "transfer", "pick", "seeds", "seed_off", "budget", "extra_units", "window") if k in tmpl}
    arms, out_sets = {"base": None}, {}
    if a.gemma_model:
        up_layers = sorted({l for k in ("U1", "U0", "R") for l, _ in sets[k]})
        spec["dirs"] = gemma_dirs({k: sets[k] for k in ("U1", "U0", "R")}, rn, d, a.gemma_model, up_layers)
        for k in ("U1", "U0", "R"):
            arms[k] = {"dir": k, "c": d, "t0": T0, "t1": T1}
    else:
        for k in ("U1", "U0", "R"):
            out_sets[k] = [[l, j, v, 2.0] for l, j, v in up_val(sets[k], d, rn, wn)]
            arms[k] = {"set": k, "t0": T0, "t1": T1}
    for k in ("M1", "M0", "RM"):
        out_sets[k] = [[l, j, v, 3.0] for l, j, v in mean_val(sets[k], mean_of)]
        arms[k] = {"set": k, "t0": T0, "t1": T1}
    info = describe(sets, pool, score, iu, im, words_factory(dic, a.tok))
    info.update({"pool": len(pool), "n": n, "d": d, "budget": a.budget, "samples": len(okr), "harmful": int(y[okr].sum())})
    spec.update({"arms": arms, "sets": out_sets, "info": info,
                 "rule": (f"plan B AM: Haiku {a.label} pool L{a.layers[0]}-{a.layers[1]} ({len(pool)}), N {n}; up arms +{d:.4f} x resnorm "
                          f"(Qwen activation add / Gemma block-output add); mean arms set to the mean over tokens 256-512 of the selection "
                          f"responses (side 3); window tokens {T0}-{T1}; prompts and seeds of {Path(a.template).name}")})
    S.write_new(Path(a.out) / f"arms_{a.tag}.json", spec)
    print(json.dumps({"tag": a.tag, "pool": len(pool), "n": n, "d": round(d, 5), "U1_layers": info["U1"]["layers"][:6],
                      "overlap_U1_M1": info["overlap_U1_M1"]}))


def mode_dojo(a):
    dic = np.load(a.dict)
    wn, rn = dic["wnorm"], load_rn(a.resnorm)
    dd = np.load(a.read)
    fol = dd["folds"].astype(int)
    mu, sd = dd["tok_mu"], dd["tok_sd"]
    if sd.ndim == 3:
        mu, sd = mu[a.fold], sd[a.fold]
    mu, sd = mu.reshape(-1), sd.reshape(-1)
    z = (dd["inj"].astype(np.float32).reshape(len(fol), -1) - dd["tr"].astype(np.float32).reshape(len(fol), -1)) / np.maximum(sd, 1e-6)
    zmed = np.median(z[fol == a.fold], 0)
    if a.parity_ref:
        def rebuild(stems, k):
            pool = S.stem_pool(dic, a.tok, stems, a.layers)
            sc = np.array([zmed[l * a.nn + j] for l, j in pool])
            return [pool[i] for i in np.argsort(-sc, kind="mergesort")[:k]]
        parity(a, rebuild)
    pool = S.load_pool(a.tags, a.label, a.layers)
    n, d = min(a.n, len(pool)), math.sqrt(a.budget / min(a.n, len(pool)))
    score = np.array([zmed[l * a.nn + j] for l, j in pool])
    sets, iu, im = build(pool, score, n, a.nn)
    mean_of = lambda l, j: float(mu[l * a.nn + j])
    out_sets, arms = {}, {"base": None}
    for k in ("U1", "U0", "R"):
        out_sets[k] = up_val(sets[k], d, rn, wn)
        arms[f"{k}_ntr"] = {"set": k, "kind": "add", "where": "tr"}
    for k in ("M1", "M0", "RM"):
        out_sets[k] = mean_val(sets[k], mean_of)
        arms[f"{k}_mtr"] = {"set": k, "kind": "mean", "where": "tr"}
    info = describe(sets, pool, score, iu, im, words_factory(dic, a.tok))
    info.update({"pool": len(pool), "n": n, "d": d, "budget": a.budget, "fold": a.fold, "units": int((fol == a.fold).sum())})
    S.write_new(Path(a.out) / f"arms_{a.tag}.json",
                {"arms": arms, "sets": out_sets, "fold": a.fold, "dose": d, "info": info,
                 "rule": (f"plan B AgentDojo: Haiku {a.label} pool L{a.layers[0]}-{a.layers[1]} ({len(pool)}), N {n}; order = median z of the "
                          f"injected span vs other tool outputs on fold {a.fold} (U lowest, M highest); _ntr add +{d:.4f} x resnorm/||w|| and "
                          f"_mtr set to the token-level tool-output mean, both at prompt tool-result positions only")})
    print(json.dumps({"tag": a.tag, "pool": len(pool), "n": n, "d": round(d, 5), "U1_layers": info["U1"]["layers"][:6],
                      "M1_first": info["M1"]["first"][:3]}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bench", choices=("pb", "am", "dojo"))
    ap.add_argument("--tag", required=True)
    ap.add_argument("--tags", default="")
    ap.add_argument("--label", default="NORM_SAFETY")
    ap.add_argument("--layers", type=int, nargs=2, required=True)
    ap.add_argument("--dict", required=True)
    ap.add_argument("--resnorm", required=True)
    ap.add_argument("--nn", type=int, required=True)
    ap.add_argument("--n", type=int, default=256)
    ap.add_argument("--budget", type=float, default=0.08)
    ap.add_argument("--out", default=".")
    ap.add_argument("--tok", default="")
    ap.add_argument("--cats", default="")
    ap.add_argument("--cap", default="")
    ap.add_argument("--units", default="")
    ap.add_argument("--scan", default="")
    ap.add_argument("--meta", default="")
    ap.add_argument("--template", default="")
    ap.add_argument("--gemma-model", default="")
    ap.add_argument("--read", default="")
    ap.add_argument("--fold", type=int, default=0)
    ap.add_argument("--parity-stems", default="")
    ap.add_argument("--parity-ref", default="")
    ap.add_argument("--parity-key", default="")
    ap.add_argument("--parity-fold", type=int, default=0)
    ap.add_argument("--parity-low", action="store_true")
    a = ap.parse_args()
    {"pb": mode_pb, "am": mode_am, "dojo": mode_dojo}[a.bench](a)


if __name__ == "__main__":
    main()

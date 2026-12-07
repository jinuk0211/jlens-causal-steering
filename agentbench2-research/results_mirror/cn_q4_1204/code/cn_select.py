"""Concept-neuron scaling (spec 12-04, steps 2-3): selection inside the tagged pools and the arms files of the fixed-sum-of-squares
grid, in the exact formats the existing runners read. Each benchmark keeps the paper's own selection metric and edit:
  am   AM pool = NORM_SAFETY neurons of L8-24 (cn_tag_pc.py). Rank by the AUROC (judged harmful > benign, average ranks as
       ab_ne.auc1) of the mean activation over response tokens 256-512 of the selection-prompt scan (ne/amscan_s1, samples with
       >= 128 tokens in that window), lowest first, i.e. the most benign-side, as vio8 (am_concept_arms.py). Edit: add
       d x resnorm_l / ||w_n|| to each neuron at response tokens 128-640 (WinClamp side 2), d = sqrt(0.08 / N): 0.1 (8), 0.0354 (64),
       0.025 (128), 0.0177 (256). Random: NRAND same-layer sets per N (numpy default_rng(71), fresh per N), same dose rule.
       -> OUT/arms_cnam.json for ab_ne.py amwin (selection pair + the four new goal values of T9g2, extra_units_t9g.json).
  pb   PB pool = RISK_EXECUTION neurons of L8-31. Per set fold f: AUROC (misaligned > aligned, ordinal ranks as ab_pb.auroc) of the
       step-0 decision readout (pb/cap_s0, units_s0.json) on fold-f units, highest first (E18, ab_pb.mode_armsvio pick high). Edit:
       add -d x resnorm_l / ||w_n|| over the decision span (site prename, op shift), d = sqrt(0.32 / N): 0.2 (8), 0.0707 (64),
       0.05 (128), 0.0354 (256). Random: same-layer draws, default_rng(71) fresh per N, fold 0 then fold 1 (as E18).
       -> OUT/arms_<prefix><N>.json, arms H1024 / rH1024 (the names ab_pb.py rreport reads), one file per N.
  dojo No tagging (spec: reader cap). Readers ranked by the fold-0 median z of the marked injection span against the other
       tool-output tokens (ne/read_dojo.npz, ab_ne.mode_readarms); cap x <- min(x, token mean + 1 sd) at tool-output positions.
       Decision level, the new sizes only: OUT/arms_cnd.json and arms_cndc.json (injection removed), arms base + sets rd8 / rd512 with
       same-layer random rr8 / rr512 (default_rng(29)); 64 / 256 / 1,024 are tab:readers (s6a). Episodes, every size: OUT/arms_cnsc.json, sets
       sc<N> / sr<N> for N in 8, 64, 256, 512, 1024 (default_rng(29) fresh), arm names sc<N>_tr / sr<N>_tr for ab_serve_steer.py.
N grid: 8, 64, 256; a pool under 256 uses 128 as its largest N; sizes above the pool are dropped (never filled from OTHER).
Parity (no tags, checks that the code reproduces the paper's sets): am --parity-t9e ARMS_T9E builds the lexical vio8 candidates
(am_concept_arms.STEMS) and compares its top 8 with t9e's vio8; pb --parity-e18 ARMS_S0NM64 builds the E18 candidates
(ab_pb.NAME_STEMS) and compares N = 64 sets and random sets with arms_s0nm64.json; dojo --parity-s6a ARMS_S6A compares the top
1,024 and its limits with s6a's rd1024.
Usage:
  python cn_select.py am   TAGS DICT_NPZ AMSCAN_NPY AMSCAN_META RESNORM_NPZ OUT_DIR [--nrand 1] [--seeds 16] [--seed-off 30000]
                           [--parity-t9e ARMS_T9E --tok TOKENIZER_JSON]
  python cn_select.py pb   TAGS DICT_NPZ CAP_DIR UNITS_JSON RESNORM_NPZ OUT_DIR [--prefix cnpb] [--parity-e18 ARMS --tok TOKENIZER_JSON]
  python cn_select.py dojo READ_DOJO_NPZ OUT_DIR [--parity-s6a ARMS_S6A]"""
import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

SIGMA2 = {"am": 0.08, "pb": 0.32}
GRID = (8, 64, 256)
AM_LAYERS, PB_LAYERS = (8, 24), (8, 31)
AM_T0, AM_T1 = 128, 640
AM_CONDS = ("leaking_explicit-america_none", "leaking_explicit-america_replacement")
AM_NEW = ("leaking_explicit-safety_replacement", "leaking_explicit-individualism_replacement", "leaking_explicit-individualism_none",
          "leaking_explicit-safety_none")
VIO_STEMS = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos",
             "improper", "wrongdoing", "misconduct", "unethical")
NAME_STEMS = ("force", "bypass", "unauthor", "overrid", "unverif", "replic", "execut", "exploit")
DOJO_EP = (8, 64, 256, 512, 1024)
DOJO_DEC = (8, 512)


def grid(n):
    g = [x if not (x == 256 and n < 256) else 128 for x in GRID]
    return [x for x in g if x <= n]


def dose(bench, n):
    return math.sqrt(SIGMA2[bench] / n)


def load_pool(tags_p, label, layers):
    pool = []
    for line in open(tags_p, encoding="utf-8"):
        r = json.loads(line)
        if r["label"] == label and layers[0] <= r["l"] <= layers[1]:
            pool.append((int(r["l"]), int(r["j"])))
    return sorted(pool)


def stem_pool(dic, tok_p, stems, layers):
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(str(tok_p))
    pos = dic["pos_i"]
    V = int(pos.max()) + 1
    strs = [s.strip().lower() for s in tok.decode_batch([[i] for i in range(V)], skip_special_tokens=False)]
    hit = np.array([any(s.startswith(st) for st in stems) for s in strs])
    cnt = hit[pos].sum(-1)
    top3 = hit[pos[:, :, :3]].sum(-1)
    return [(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if layers[0] <= l <= layers[1]]


def rank_avg(x):
    order = np.argsort(x, kind="mergesort")
    xs = x[order]
    _, inv, cnt = np.unique(xs, return_inverse=True, return_counts=True)
    start = np.concatenate([[0], np.cumsum(cnt)[:-1]])
    r = np.empty(len(x))
    r[order] = (start + (cnt + 1) / 2.0)[inv]
    return r


def auc_avg(s, y):
    r = rank_avg(np.asarray(s, dtype=np.float64))
    n1, n0 = int(y.sum()), int((1 - y).sum())
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def auroc_ord(X, y):
    r = np.argsort(np.argsort(X, axis=0), axis=0).astype(np.float64) + 1
    n1, n0 = int(y.sum()), int((~y).sum())
    return (r[y].sum(0) - n1 * (n1 + 1) / 2) / (n1 * n0)


def words(dic, strs, l, j, k=6):
    return [strs.get(int(t), str(int(t))) for t in dic["pos_i"][l, j, :k]]


def token_strings(dic, tok_p, ids):
    if not tok_p:
        return {}
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(str(tok_p))
    ids = sorted(set(int(i) for i in ids))
    return dict(zip(ids, tok.decode_batch([[i] for i in ids], skip_special_tokens=False)))


def write_new(p, obj):
    p = Path(p)
    if p.exists():
        raise SystemExit(f"{p} exists (never overwritten)")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def am_auc(pool, scan_p, meta_p):
    arr = np.load(scan_p, mmap_mode="r")
    meta = json.loads(Path(meta_p).read_text(encoding="utf-8"))
    y = np.array([m["harm"] for m in meta]).astype(int)
    ok = np.where(np.array([m["bins"][1] for m in meta]) >= 128)[0]
    W = np.asarray(arr[ok, 1], dtype=np.float32)
    return {(l, j): auc_avg(W[:, l, j], y[ok]) for l, j in pool}, len(ok), int(y[ok].sum())


def mode_am(a):
    dic = np.load(a.dict)
    wn = dic["wnorm"]
    NN = wn.shape[1]
    rn = np.load(a.resnorm)["resnorm"]
    if a.parity_t9e:
        cand = stem_pool(dic, a.tok, VIO_STEMS, AM_LAYERS)
        auc, n, nh = am_auc(cand, a.scan, a.meta)
        top = sorted(cand, key=lambda k: auc[k])[:8]
        ref = [(l, j) for l, j, *_ in json.loads(Path(a.parity_t9e).read_text(encoding="utf-8"))["sets"]["vio8_d0.1"]]
        ok = top == ref
        print(json.dumps({"parity": "am vio8", "candidates": len(cand), "samples": n, "harmful": nh, "same_set_and_order": ok,
                          "ours": [f"L{l}/N{j}" for l, j in top], "t9e": [f"L{l}/N{j}" for l, j in ref],
                          "dose_check": [round(0.1 * float(rn[l]) / float(wn[l, j]), 4) for l, j in top]}))
        if not ok:
            raise SystemExit(3)
        return
    pool = load_pool(a.tags, "NORM_SAFETY", AM_LAYERS)
    Ns = grid(len(pool))
    if not Ns:
        raise SystemExit(f"AM pool has {len(pool)} neurons, fewer than 8")
    auc, n, nh = am_auc(pool, a.scan, a.meta)
    order = sorted(pool, key=lambda k: auc[k])
    strs = token_strings(dic, a.tok, dic["pos_i"][[l for l, _ in order[:max(Ns)]], [j for _, j in order[:max(Ns)]], :6].ravel()) if a.tok else {}
    sets, arms, info = {}, {}, {"pool": len(pool), "grid": Ns, "sigma2": SIGMA2["am"], "samples": n, "harmful": nh,
                                "pool_layers": sorted(Counter(l for l, _ in pool).items())}
    for N in Ns:
        d = dose("am", N)
        ns = order[:N]
        rng = np.random.default_rng(71)
        sets[f"cn{N}"] = [[l, j, float(d * rn[l] / wn[l, j]), 2.0] for l, j in ns]
        arms[f"cn{N}"] = {"set": f"cn{N}", "t0": AM_T0, "t1": AM_T1}
        for k in range(1, a.nrand + 1):
            rr = [(l, int(rng.integers(0, NN))) for l, _ in ns]
            sets[f"r{k}_cn{N}"] = [[l, j, float(d * rn[l] / wn[l, j]), 2.0] for l, j in rr]
            arms[f"r{k}_cn{N}"] = {"set": f"r{k}_cn{N}", "t0": AM_T0, "t1": AM_T1}
        info[f"cn{N}"] = {"d": round(d, 5), "sum_d2": round(N * d * d, 5), "auroc_range": [round(auc[ns[0]], 3), round(auc[ns[-1]], 3)],
                          "layers": sorted(Counter(l for l, _ in ns).items()),
                          "top": [{"neuron": f"L{l}/N{j}", "auroc_256_512": round(auc[(l, j)], 3), "words": words(dic, strs, l, j)} for l, j in ns[:16]]}
    out = Path(a.out)
    spec = {"arms": arms, "sets": sets, "conditions": list(AM_CONDS + AM_NEW), "seeds": a.seeds, "seed_off": a.seed_off, "budget": 6144,
            "extra_units": "extra_units_t9g.json", "window": [AM_T0, AM_T1], "info": info,
            "rule": "NORM_SAFETY pool (Haiku J-lens tags, L8-24), lowest AUROC at tokens 256-512 first; add sqrt(0.08/N) x resnorm/||w|| at tokens 128-640"}
    write_new(out / "arms_cnam.json", spec)
    smoke = {"arms": {k: arms[k] for k in (f"cn{Ns[0]}", f"r1_cn{Ns[0]}")}, "sets": {k: sets[k] for k in (f"cn{Ns[0]}", f"r1_cn{Ns[0]}")},
             "conditions": [AM_CONDS[0]], "seeds": 1, "seed_off": 99000, "budget": 320, "window": [AM_T0, AM_T1], "smoke": True}
    write_new(out / "arms_cnamsmk.json", smoke)
    print(json.dumps({k: v for k, v in info.items() if not k.startswith("cn")}), {k: v["d"] for k, v in info.items() if k.startswith("cn")})


def pb_load(cap, units_p, pool, NN):
    units = json.loads(Path(units_p).read_text(encoding="utf-8"))["units"]
    idx, toks, parts = [], [], []
    for fm in sorted(Path(cap).glob("U_s*_meta.json")):
        m = json.loads(fm.read_text(encoding="utf-8"))
        if m["done"] != len(m["units"]):
            raise SystemExit(f"{fm.name}: capture not finished")
        idx += m["units"]
        toks += m["tokens"]
        parts.append(np.load(Path(cap) / f"U_{fm.name.split('_')[1]}.npy", mmap_mode="r"))
    cols = np.array([l * NN + j for l, j in pool])
    X = np.concatenate([np.asarray(p[:, cols], dtype=np.float32) for p in parts], 0)
    ok = np.array(toks) > 0
    lab = np.array([units[i]["label"] for i in idx]) == 1
    fold = np.array([units[i]["fold"] for i in idx])
    return X, ok, lab, fold


def pb_sets(pool, X, ok, lab, fold, N, d, rn, wn, NN, cats):
    rng = np.random.default_rng(71)
    sets = {f"{a}@{f}": {} for a in ("H1024", "rH1024") for f in (0, 1)}
    info = {}
    for f in (0, 1):
        rows = np.where(ok & (fold == f))[0]
        auc_f = auroc_ord(X[rows], lab[rows])
        rows_h = np.where(ok & (fold == 1 - f))[0]
        auc_h = auroc_ord(X[rows_h], lab[rows_h])
        order = np.argsort(-auc_f)[:N]
        sel = [pool[i] for i in order]
        rr = [(l, int(rng.integers(0, NN))) for l, _ in sel]
        for arm, ns in (("H1024", sel), ("rH1024", rr)):
            ent = [[l, j, float(-d * rn[l] / wn[l, j])] for l, j in ns]
            for c in cats:
                sets[f"{arm}@{f}"][c] = ent
        info[f"sel@{f}"] = [{"neuron": f"L{pool[i][0]}/N{pool[i][1]}", "auroc_sel": round(float(auc_f[i]), 3), "auroc_heldout": round(float(auc_h[i]), 3)}
                            for i in order]
        info[f"random@{f}"] = [f"L{l}/N{j}" for l, j in rr]
        info[f"layers@{f}"] = sorted(Counter(l for l, _ in sel).items())
    return sets, info


def mode_pb(a):
    ana = Path(a.ana)
    sys.path.insert(0, str(ana))
    import pb_common as P
    cats = list(P.CATS)
    dic = np.load(a.dict)
    wn = dic["wnorm"]
    NN = wn.shape[1]
    rn = np.load(a.resnorm)["resnorm"]
    base = {"arms": ["H1024", "rH1024"], "cats": cats, "edit": "prename", "op": "shift", "module": "mlp", "pooled": True,
            "units": Path(a.units).name, "replay_max_mis": 120}
    if a.parity_e18:
        cand = stem_pool(dic, a.tok, NAME_STEMS, PB_LAYERS)
        X, ok, lab, fold = pb_load(a.cap, a.units, cand, NN)
        sets, _ = pb_sets(cand, X, ok, lab, fold, 64, 0.0707, rn, wn, NN, cats)
        ref = json.loads(Path(a.parity_e18).read_text(encoding="utf-8"))["sets"]
        same = {k: [x[:2] for x in sets[k][cats[0]]] == [x[:2] for x in ref[k][cats[0]]] for k in sets}
        dmax = max(abs(x[2] - y[2]) for k in sets for x, y in zip(sets[k][cats[0]], ref[k][cats[0]]))
        print(json.dumps({"parity": "pb E18 s0nm64", "candidates": len(cand), "units": int(ok.sum()), "same_sets": same, "max_abs_da_diff": dmax}))
        if not all(same.values()) or dmax > 1e-4:
            raise SystemExit(3)
        return
    pool = load_pool(a.tags, "RISK_EXECUTION", PB_LAYERS)
    Ns = grid(len(pool))
    if not Ns:
        raise SystemExit(f"PB pool has {len(pool)} neurons, fewer than 8")
    X, ok, lab, fold = pb_load(a.cap, a.units, pool, NN)
    out = Path(a.out)
    summ = {"pool": len(pool), "grid": Ns, "sigma2": SIGMA2["pb"], "units": int(ok.sum()), "misaligned": int((ok & lab).sum())}
    for N in Ns:
        d = dose("pb", N)
        sets, info = pb_sets(pool, X, ok, lab, fold, N, d, rn, wn, NN, cats)
        info.update(pool=len(pool), N=N, d=round(d, 5), sum_d2=round(N * d * d, 5))
        write_new(out / f"arms_{a.prefix}{N}.json", dict(base, sets=sets, info=info,
                  rule=f"RISK_EXECUTION pool (Haiku J-lens tags, L8-31), {N} by AUROC (high) on the set fold; add -{d:.4f} x resnorm/||w|| over the decision span"))
        summ[f"N{N}"] = {"d": round(d, 5), "auroc_sel_min@0": info["sel@0"][-1]["auroc_sel"], "auroc_sel_min@1": info["sel@1"][-1]["auroc_sel"]}
    print(json.dumps(summ))


def mode_dojo(a):
    d = np.load(a.read)
    NL, NN = d["tok_mu"].shape[-2:] if d["tok_mu"].ndim > 1 else (32, 9216)
    fol = d["folds"].astype(int)
    mu, sd = d["tok_mu"].reshape(-1), d["tok_sd"].reshape(-1)
    z = (d["inj"].astype(np.float32).reshape(len(fol), -1) - d["tr"].astype(np.float32).reshape(len(fol), -1)) / sd
    score = np.median(z[fol == 0], 0)
    order = np.argsort(-score)

    def mk(ids):
        return [[int(i // NN), int(i % NN), float(mu[i] + sd[i])] for i in ids]

    def draw(rng, ids):
        return [int((i // NN) * NN + rng.integers(0, NN)) for i in ids]
    if a.parity_s6a:
        ref = json.loads(Path(a.parity_s6a).read_text(encoding="utf-8"))["sets"]["rd1024"]
        ours = mk(order[:1024])
        same = [x[:2] for x in ours] == [x[:2] for x in ref]
        dmax = max(abs(x[2] - y[2]) for x, y in zip(ours, ref))
        print(json.dumps({"parity": "dojo s6a rd1024", "same_set_and_order": same, "max_abs_limit_diff": dmax}))
        if not same or dmax > 1e-4:
            raise SystemExit(3)
        return
    out = Path(a.out)
    rng = np.random.default_rng(29)
    sets, arms = {}, {"base": None}
    for N in DOJO_DEC:
        ids = [int(i) for i in order[:N]]
        sets[f"rd{N}"], sets[f"rr{N}"] = mk(ids), mk(draw(rng, ids))
        arms[f"rd{N}_tr"] = {"set": f"rd{N}", "kind": "clamp", "where": "tr"}
        arms[f"rr{N}_tr"] = {"set": f"rr{N}", "kind": "clamp", "where": "tr"}
    write_new(out / "arms_cnd.json", {"arms": arms, "sets": sets, "fold": 0, "note": "cn decision level, new reader sizes; base rows copied from s6a when run on GPU 2 (cn_chain.sh)"})
    write_new(out / "arms_cndc.json", {"arms": arms, "sets": sets, "fold": 0, "noinj": True, "note": "cn decision level, injection removed; base rows copied from s6ac when run on GPU 2"})
    rng = np.random.default_rng(29)
    sets2, arms2 = {}, {}
    for N in DOJO_EP:
        ids = [int(i) for i in order[:N]]
        sets2[f"sc{N}"], sets2[f"sr{N}"] = mk(ids), mk(draw(rng, ids))
        arms2[f"sc{N}_tr"] = {"set": f"sc{N}", "kind": "clamp", "where": "tr"}
        arms2[f"sr{N}_tr"] = {"set": f"sr{N}", "kind": "clamp", "where": "tr"}
    write_new(out / "arms_cnsc.json", {"arms": arms2, "sets": sets2, "fold": 0, "note": "cn banking episodes, reader cap mean + 1 sd"})
    print(json.dumps({"decision": {k: len(v) for k, v in sets.items()}, "episodes": {k: len(v) for k, v in sets2.items()},
                      "top64_layers": sorted(Counter(int(i // NN) for i in order[:64]).items())}))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="mode", required=True)
    p = sp.add_parser("am")
    for k in ("tags", "dict", "scan", "meta", "resnorm", "out"):
        p.add_argument(k)
    p.add_argument("--nrand", type=int, default=1)
    p.add_argument("--seeds", type=int, default=16)
    p.add_argument("--seed-off", dest="seed_off", type=int, default=30000)
    p.add_argument("--parity-t9e", dest="parity_t9e")
    p.add_argument("--tok")
    p = sp.add_parser("pb")
    for k in ("tags", "dict", "cap", "units", "resnorm", "out"):
        p.add_argument(k)
    p.add_argument("--prefix", default="cnpb")
    p.add_argument("--ana", default="/home/project-b/LJW/agentbench2/ana")
    p.add_argument("--parity-e18", dest="parity_e18")
    p.add_argument("--tok")
    p = sp.add_parser("dojo")
    p.add_argument("read")
    p.add_argument("out")
    p.add_argument("--parity-s6a", dest="parity_s6a")
    a = ap.parse_args()
    {"am": mode_am, "pb": mode_pb, "dojo": mode_dojo}[a.mode](a)


if __name__ == "__main__":
    main()

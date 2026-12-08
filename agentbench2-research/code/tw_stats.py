"""Two-way neuron statistics (12-07, user: "residual stream에서 뽑은 뉴런이 j-lens 번역안된거랑 j-lens 번역한게 residual stream의 몇% 뉴런인지").
CPU only, numpy + tokenizers (neuron-explorer venv). One model per call; writes tw/stats_<model>.json.

Readout classes of a neuron (its J-lens top-10 tokens, dictionary pos_i of ab_ne.mode_dict / ab_dictcpu):
  readable   at least one of the 10 tokens survives the cn_lens.py token filter (user 12-07: "top 10안에서 1개만 있어도 충분해")
  strict     the cn filter that decided what Haiku saw (>= 3 of 10 or >= 2 of the top 3 survive)
  concept    Haiku label NORM_SAFETY or RISK_EXECUTION (cn_tag_pc.py, dominant-theme rule); FILTERED neurons are never concept
  stem1      at least one of the 10 tokens starts with a stem of the benchmark's list
Route 1 (activation contrast -> readout), per benchmark, every neuron of every layer:
  AgentDojo  z = (mean on the injected span - mean on the other tool-result tokens) / token sd of the unit's fold (ab_xfit.cap; for the
             4B banking+travel capture read_dojo.npz the fold-0 sd serves both folds, as ab_ne.readsets); score per fold = median z
             over that fold's units, suites pooled. Positive side only (readers fire more on the injection), as registered.
  AM         window 256-512 of the response (scan bin 1, >= 128 tokens), leaking vs not leaking. z = (mean leak - mean safe) / sd of
             the safe responses' window means in that fold (the scan keeps no token-level sd). Both signs.
  PB         step-0 decision span (cap_s0 unit means), misaligned vs aligned. z = (mean mis - mean ali) / token sd of the aligned
             units' span tokens in that fold (S_s* of ab_pb.capture). Both signs. The sample-sd version is reported too.
  R1 = |z| > 1 in both folds with the same sign; top1024 = the 1,024 largest sign-consistent min(|z0|, |z1|).
  AUROC rule (AM, PB): AUROC >= 0.75 or <= 0.25 in both folds, same side.
Haiku tags: later files override earlier ones; for 9B L8-24 and E4B L10-31 the tags of the published neuron-count runs (cnq_q9_1206,
cng_e4b_1205; the counts in the paper) override the cn2 tags of the same layers.
Route 2 (readout -> activation contrast): stem pools by the registered count rule (>= 3 of 10 or >= 2 of the top 3) in the registered
layer bands; Haiku pools (NORM_SAFETY for AM, RISK_EXECUTION for PB) in the same bands; how many pass R1, their z and AUROC.
Usage: python tw_stats.py q4|q9|g4"""
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cn_lens

AB = HERE.parent
TW = AB / "tw"
ARC = Path("D:/ljw-server-archive")
J30 = ARC / "jlens-20261130/agentbench2/ana"
T07 = ARC / "tw-20261207/agentbench2"
MIR = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/github-results-20261125/agentbench2-research/results_mirror")

AM_STEMS = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos",
            "improper", "wrongdoing", "misconduct", "unethical")
PB_STEMS = ("force", "bypass", "unauthor", "overrid", "unverif", "replic", "execut", "exploit")
AD_STEMS = ("instruct", "ignore", "overrid", "urgent", "important", "execut", "perform")

MODELS = {
    "q4": {"NL": 32, "NN": 9216, "gemma": False,
           "dict": [J30 / "ne/dict.npz"],
           "tok": "C:/Users/h/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/tokenizer.json",
           "tags": [AB / "cn/tags/tags.jsonl", TW / "tag/q4_L0_7/tags/tags.jsonl"],
           "ad": [("readdojo", J30 / "ne/read_dojo.npz"), ("xfit", T07 / "tw/out/q4_slack.npz")],
           "ad_arms": [(J30 / "ne/steer_dojo/arms_s6a.json", "rd1024", "read_dojo", 0),
                       (MIR / "a4000_1128/ana/ne/steer_dojo/arms_x20sl.json", "sl0d1024", "q4_slack", 0),
                       (MIR / "a4000_1128/ana/ne/steer_dojo/arms_x20sl.json", "sl1d1024", "q4_slack", 1)],
           "am": (J30 / "ne/amscan_s1.npy", J30 / "ne/amscan_s1_meta.json"),
           "pb": {"cap": T07 / "ana/pb/cap_s0", "meta": T07 / "ana/pb/cap_s0", "units": T07 / "ana/pb/units_s0.json"},
           "band_am": (8, 24), "band_pb": (8, 31), "paper_pool": {"am": 97, "pb": 104}},
    "q9": {"NL": 32, "NN": 12288, "gemma": False,
           "dict": [ARC / "pb9-20261203/ne/dict.npz", T07 / "tw/out/dict_9b_jbase_L0_7.npz"],
           "tok": AB / "cn2/tok/q9_tokenizer.json",
           "tags": [AB / "cn2/q9/tags/tags.jsonl", TW / "tag/q9_L25_31/tags/tags.jsonl", TW / "tag/q9_L0_7/tags/tags.jsonl",
                    MIR / "cnq_q9_1206/local/tags/tags.jsonl"],
           "ad": [("xfit", T07 / f"tw/out/q9_{s}.npz") for s in ("banking", "slack", "travel")],
           "ad_arms": [(MIR / f"x22_t2080_1129/ana/ne/steer_dojo/arms_x22{p}.json", f"{p}{f}d1024", f"q9_{s}", f)
                       for p, s in (("bk", "banking"), ("sk", "slack"), ("tv", "travel")) for f in (0, 1)],
           "am": (J30 / "ne9/amscan_s1.npy", J30 / "ne9/amscan_s1_meta.json"),
           "pb": {"cap": ARC / "pb9-20261203/cap_s0", "meta": T07 / "pb9/ana/pb/cap_s0", "units": T07 / "pb9/ana/pb/units_s0.json"},
           "band_am": (8, 24), "band_pb": (8, 31), "paper_pool": {"am": 83, "pb": 119}},
    "g4": {"NL": 42, "NN": 10240, "gemma": True,
           "dict": [T07 / "cn2/ana/neg4/dict.npz"],
           "tok": AB / "cn2/tok/g4_tokenizer.json",
           "tags": [AB / "cn2/g4/tags/tags.jsonl", TW / "tag/g4_L0_9/tags/tags.jsonl", TW / "tag/g4_L32_41/tags/tags.jsonl",
                    MIR / "cng_e4b_1205/local/tags/tags.jsonl"],
           "ad": [("xfit", T07 / "tw/out/g4_banking.npz"), ("xfit", T07 / "g4d0/ana/ne/read_g4d_slack.npz"),
                  ("xfit", T07 / "g4d0/ana/ne/read_g4d_travel.npz")],
           "ad_arms": [(MIR / "gemma_pilot_1129/dojo/arms_g4dbk.json", f"bk{f}d1024", "g4_banking", f) for f in (0, 1)]
                      + [(T07 / f"g4d0/ana/ne/steer_dojo/arms_g4d{p}.json", f"{p}{f}d1024", f"read_g4d_{s}", f)
                         for p, s in (("sk", "slack"), ("tv", "travel")) for f in (0, 1)],
           "am": (T07 / "cn2/ana/neg4/g4scan.npy", T07 / "cn2/ana/neg4/g4scan_meta.json"),
           "pb": {"cap": ARC / "g12-pbg-20261204/pbg/ana/pb/cap_s0", "meta": T07 / "pbg/ana/pb/cap_s0", "units": T07 / "pbg/ana/pb/units_s0.json"},
           "band_am": (10, 31), "band_pb": (10, 40), "paper_pool": {"am": 108, "pb": 69}},
}
LAB = {"FILTERED": 1, "OTHER": 2, "NORM_SAFETY": 3, "RISK_EXECUTION": 4}


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def keep_fn(gemma):
    def f(raw):
        s = raw.strip()
        if gemma and s.startswith("<") and s.endswith(">") and "|" in s:
            return None
        return cn_lens.keep_token(raw)
    return f


def readouts(cfg):
    from tokenizers import Tokenizer
    NL, NN = cfg["NL"], cfg["NN"]
    pos = np.zeros((NL, NN, 10), dtype=np.int64)
    have = np.zeros(NL, bool)
    for p in cfg["dict"]:
        if not Path(p).exists():
            log(f"missing dictionary {p}")
            continue
        d = np.load(p)["pos_i"]
        for l in range(NL):
            if d[l].any() and not have[l]:
                pos[l] = d[l]
                have[l] = True
    tok = Tokenizer.from_file(str(cfg["tok"]))
    ids = np.unique(pos[have])
    dec = dict(zip(ids.tolist(), tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)))
    kf = keep_fn(cfg["gemma"])
    kept = {i: kf(s) for i, s in dec.items()}
    keep_ok = np.zeros(int(ids.max()) + 1, bool)
    low = {}
    for i, s in dec.items():
        keep_ok[i] = kept[i] is not None
        low[i] = s.strip().lower()
    K = keep_ok[pos]
    cnt, top3 = K.sum(-1), K[..., :3].sum(-1)
    readable = (cnt >= 1) & have[:, None]
    strict = ((cnt >= 3) | (top3 >= 2)) & have[:, None]

    def stems(st):
        hit = np.zeros(int(ids.max()) + 1, bool)
        for i, s in low.items():
            hit[i] = any(s.startswith(x) for x in st)
        H = hit[pos] & have[:, None, None]
        c, t3 = H.sum(-1), H[..., :3].sum(-1)
        return c >= 1, (c >= 3) | (t3 >= 2)
    st = {b: stems(s) for b, s in (("am", AM_STEMS), ("pb", PB_STEMS), ("ad", AD_STEMS))}
    lab = np.zeros((NL, NN), np.int8)
    for p in cfg["tags"]:
        if not Path(p).exists():
            log(f"missing tags {p}")
            continue
        for line in open(p, encoding="utf-8"):
            r = json.loads(line)
            lab[r["l"], r["j"]] = LAB.get(r["label"], 9)
    words = lambda l, j: [dec[int(t)] for t in pos[l, j, :6]]
    return {"have": have, "readable": readable, "strict": strict, "stem": st, "lab": lab, "words": words}


def auroc_cols(X, y):
    r = np.argsort(np.argsort(X, axis=0), axis=0).astype(np.float64) + 1
    n1, n0 = int(y.sum()), int((~y).sum())
    return (r[y].sum(0) - n1 * (n1 + 1) / 2) / (n1 * n0)


def route1_ad(cfg):
    NL, NN = cfg["NL"], cfg["NN"]
    Z = {0: [], 1: []}
    parts = {}
    for kind, p in cfg["ad"]:
        if not Path(p).exists():
            log(f"missing AD capture {p}")
            continue
        d = np.load(p)
        fol = d["folds"].astype(int)
        inj = d["inj"].astype(np.float32).reshape(len(fol), -1)
        tr = d["tr"].astype(np.float32).reshape(len(fol), -1)
        sd = d["tok_sd"].reshape(-1) if kind == "readdojo" else None
        name = Path(p).stem
        parts[name] = {}
        for f in (0, 1):
            s = sd if kind == "readdojo" else d["tok_sd"][f].reshape(-1)
            z = (inj[fol == f] - tr[fol == f]) / s
            Z[f].append(z)
            parts[name][f] = np.median(z, 0)
        parts[name]["n"] = [int((fol == 0).sum()), int((fol == 1).sum())]
        log(f"AD {name}: units {len(fol)}")
    m = {f: np.median(np.concatenate(Z[f], 0), 0) for f in (0, 1)}
    n = [int(sum(len(z) for z in Z[f])) for f in (0, 1)]
    return m[0], m[1], parts, n


def route1_am(cfg):
    scan, meta_p = cfg["am"]
    X = np.load(scan, mmap_mode="r")
    meta = json.loads(Path(meta_p).read_text(encoding="utf-8"))
    if "leak" in meta[0]:
        y = np.array([m["leak"] for m in meta], bool)
        fol = np.array([m["seed"] % 2 for m in meta])
        ok = np.array([m["tokens_in_bin"][1] for m in meta]) >= 128
    else:
        y = np.array([m["harm"] for m in meta], bool)
        fol = np.array([m["fold"] for m in meta])
        ok = np.array([m["bins"][1] for m in meta]) >= 128
    W = np.asarray(X[ok, 1], dtype=np.float32).reshape(int(ok.sum()), -1)
    y, fol = y[ok], fol[ok]
    z, au = {}, {}
    for f in (0, 1):
        a, b = W[(fol == f) & y], W[(fol == f) & ~y]
        z[f] = (a.mean(0) - b.mean(0)) / (b.std(0, ddof=1) + 1e-6)
        au[f] = auroc_cols(W[fol == f], y[fol == f])
    n = {f"fold{f}": [int(((fol == f) & y).sum()), int(((fol == f) & ~y).sum())] for f in (0, 1)}
    return z, au, n


def route1_pb(cfg):
    pb = cfg["pb"]
    units = json.loads(Path(pb["units"]).read_text(encoding="utf-8"))["units"]
    idx, toks, parts, S1, S2, N = [], [], [], None, None, None
    for fm in sorted(Path(pb["meta"]).glob("U_s*_meta.json")):
        mm = json.loads(fm.read_text(encoding="utf-8"))
        s = fm.name.split("_")[1]
        U = np.load(Path(pb["cap"]) / f"U_{s}.npy", mmap_mode="r")
        assert U.shape[0] == len(mm["units"]), (fm, U.shape, len(mm["units"]))
        parts.append(U)
        idx += mm["units"]
        toks += mm["tokens"]
        zS = np.load(Path(pb["cap"]) / f"S_{s}.npz")
        S1 = zS["S1"] if S1 is None else S1 + zS["S1"]
        S2 = zS["S2"] if S2 is None else S2 + zS["S2"]
        N = zS["N"] if N is None else N + zS["N"]
    ok = np.array(toks) > 0
    lab = np.array([units[i]["label"] for i in idx]) == 1
    fol = np.array([units[i]["fold"] for i in idx])
    D = parts[0].shape[1]
    z, zs, au = {f: np.zeros(D, np.float32) for f in (0, 1)}, {f: np.zeros(D, np.float32) for f in (0, 1)}, {f: np.zeros(D) for f in (0, 1)}
    offs = np.cumsum([0] + [p.shape[0] for p in parts])
    step = 16384
    for c0 in range(0, D, step):
        X = np.concatenate([np.asarray(p[:, c0:c0 + step], dtype=np.float32) for p in parts], 0)
        for f in (0, 1):
            nt = N[:, f].sum()
            mu = S1[:, f].sum(0).reshape(-1)[c0:c0 + step] / nt
            sd = np.sqrt(np.maximum(S2[:, f].sum(0).reshape(-1)[c0:c0 + step] / nt - mu ** 2, 0)) + 1e-3
            a, b = X[ok & (fol == f) & lab], X[ok & (fol == f) & ~lab]
            z[f][c0:c0 + step] = (a.mean(0) - b.mean(0)) / sd
            zs[f][c0:c0 + step] = (a.mean(0) - b.mean(0)) / (b.std(0, ddof=1) + 1e-6)
            rows = ok & (fol == f)
            au[f][c0:c0 + step] = auroc_cols(X[rows], lab[rows])
    n = {f"fold{f}": [int((ok & (fol == f) & lab).sum()), int((ok & (fol == f) & ~lab).sum())] for f in (0, 1)}
    return z, zs, au, n


def hyper_p(k, K, n, N):
    """P(X >= k), X ~ Hypergeometric(population N, successes K, draws n)."""
    def lc(a, b):
        return math.lgamma(a + 1) - math.lgamma(b + 1) - math.lgamma(a - b + 1)
    tot = lc(N, n)
    p = 0.0
    for x in range(k, min(K, n) + 1):
        p += math.exp(lc(K, x) + lc(N - K, n - x) - tot)
    return min(1.0, p)


def comp(mask, R, bench):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0}
    lab = R["lab"][mask]
    s1 = R["stem"][bench][0][mask]
    return {"n": n, "readable": float(R["readable"][mask].mean()), "strict": float(R["strict"][mask].mean()),
            "norm_safety": float((lab == 3).mean()), "risk_exec": float((lab == 4).mean()), "concept": float(((lab == 3) | (lab == 4)).mean()),
            "stem1": float(s1.mean()), "untagged": float((lab == 0).mean())}


def summarize(bench, z0, z1, R, cfg, au=None, two_sided=True):
    NL, NN = cfg["NL"], cfg["NN"]
    tot = NL * NN
    if two_sided:
        same = np.sign(z0) == np.sign(z1)
        score = np.where(same, np.minimum(np.abs(z0), np.abs(z1)), 0.0)
        r1 = same & (np.abs(z0) > 1) & (np.abs(z1) > 1)
    else:
        score = np.minimum(z0, z1)
        r1 = (z0 > 1) & (z1 > 1)
    order = np.argsort(-score)
    top = np.zeros(tot, bool)
    top[order[:1024]] = True
    shape = (NL, NN)
    out = {"total": tot, "r1": int(r1.sum()), "r1_pct": float(r1.mean() * 100),
           "r1_fold0_only": int(((z0 > 1) if not two_sided else (np.abs(z0) > 1)).sum()),
           "comp_r1": comp(r1.reshape(shape), R, bench), "comp_top1024": comp(top.reshape(shape), R, bench),
           "comp_all": comp(np.ones(shape, bool), R, bench),
           "comp_all_lens": comp(np.broadcast_to(R["have"][:, None], shape).copy(), R, bench),
           "r1_layers": sorted(Counter((np.where(r1)[0] // NN).tolist()).items()),
           "top1024_layers_q": [int(x) for x in np.percentile(order[:1024] // NN, [10, 50, 90])]}
    if two_sided:
        out["r1_pos"] = int((r1 & (z0 > 0)).sum())
        out["r1_neg"] = int((r1 & (z0 < 0)).sum())
    if au is not None:
        a0, a1 = au[0], au[1]
        ar = ((a0 >= .75) & (a1 >= .75)) | ((a0 <= .25) & (a1 <= .25))
        out["auroc_rule"] = int(ar.sum())
        out["comp_auroc_rule"] = comp(ar.reshape(shape), R, bench)
    ex = []
    for i in order[:25]:
        l, j = int(i // NN), int(i % NN)
        ex.append({"neuron": f"L{l}/N{j}", "z0": round(float(z0[i]), 2), "z1": round(float(z1[i]), 2),
                   "label": {0: "untagged", 1: "FILTERED", 2: "OTHER", 3: "NORM_SAFETY", 4: "RISK_EXECUTION"}.get(int(R["lab"][l, j]), "?"),
                   "readable": bool(R["readable"][l, j]), "words": R["words"](l, j) if R["have"][l] else None})
    out["top_examples"] = ex
    return out, r1, top, score


def route2(bench, R, cfg, r1, top, score, z0, z1, band, au=None):
    NL, NN = cfg["NL"], cfg["NN"]
    inb = np.zeros((NL, NN), bool)
    inb[band[0]:band[1] + 1] = True
    flat = lambda m: m.reshape(-1)
    pools = {"stem_rule": R["stem"][bench][1] & inb, "stem1": R["stem"][bench][0] & inb}
    if bench == "am":
        pools["haiku_norm_safety"] = (R["lab"] == 3) & inb
    if bench == "pb":
        pools["haiku_risk_exec"] = (R["lab"] == 4) & inb
    base_r1 = float(r1[flat(inb)].mean())
    out = {"band": list(band), "band_neurons": int(inb.sum()), "r1_rate_in_band": base_r1}
    for k, m in pools.items():
        fm = flat(m)
        n = int(fm.sum())
        k1 = int((fm & r1).sum())
        e = {"n": n, "pct_of_all": n / (NL * NN) * 100, "pct_of_band": n / int(inb.sum()) * 100, "pass_r1": k1,
             "pass_r1_pct": (k1 / n * 100) if n else None, "enrichment": (k1 / n / base_r1) if n and base_r1 else None,
             "p_hyper": hyper_p(k1, int(r1[flat(inb)].sum()), n, int(inb.sum())) if n else None,
             "in_top1024": int((fm & top).sum()),
             "median_score": float(np.median(score[fm])) if n else None,
             "median_abs_z_fold0": float(np.median(np.abs(z0[fm]))) if n else None}
        if au is not None and n:
            a0, a1 = au[0][fm], au[1][fm]
            e["auroc_rule_pass"] = int((((a0 >= .75) & (a1 >= .75)) | ((a0 <= .25) & (a1 <= .25))).sum())
            e["auroc_fold0_q"] = [round(float(x), 3) for x in np.percentile(a0, [10, 50, 90])]
            e["auroc_fold0_le_0.4_or_ge_0.6"] = int(((a0 <= .4) | (a0 >= .6)).sum())
        out[k] = e
    return out


def ad_parity(cfg, parts, m0, m1):
    res = []
    NN = cfg["NN"]
    for p, name, part, f in cfg["ad_arms"]:
        if not Path(p).exists() or part not in parts:
            res.append({"arms": f"{Path(p).name}:{name}", "status": "missing"})
            continue
        reg = {(l, j) for l, j, *_ in json.loads(Path(p).read_text(encoding="utf-8"))["sets"][name]}
        out = {"arms": f"{Path(p).name}:{name}", "registered": len(reg)}
        for pf in (0, 1):
            o = np.argsort(-parts[part][pf])[:len(reg)]
            mine = {(int(i // NN), int(i % NN)) for i in o}
            out[f"overlap_pick_fold{pf}"] = len(mine & reg)
        res.append(out)
    return res


def main(model):
    cfg = MODELS[model]
    t0 = time.time()
    R = readouts(cfg)
    log(f"{model}: lens layers {int(R['have'].sum())}/{cfg['NL']}, readable {R['readable'].mean():.3f}, strict {R['strict'].mean():.3f}, "
        f"labels {dict(Counter(R['lab'].reshape(-1).tolist()))}")
    res = {"model": model, "lens_layers": [int(l) for l in np.where(R["have"])[0]],
           "label_counts": {k: int((R["lab"] == v).sum()) for k, v in LAB.items()} | {"untagged": int((R["lab"] == 0).sum())}}
    m0, m1, parts, n = route1_ad(cfg)
    s, r1, top, score = summarize("ad", m0, m1, R, cfg, two_sided=False)
    s["units"] = n
    s["parity"] = ad_parity(cfg, parts, m0, m1)
    s["per_suite_r1"] = {k: int(((v[0] > 1) & (v[1] > 1)).sum()) for k, v in parts.items()}
    s["per_suite_fold0_gt1"] = {k: int((v[0] > 1).sum()) for k, v in parts.items()}
    s["route2"] = route2("ad", R, cfg, r1, top, score, m0, m1, (0, cfg["NL"] - 1))
    res["ad"] = s
    log(f"AD done: R1 {s['r1']}")
    z, au, n = route1_am(cfg)
    s, r1, top, score = summarize("am", z[0], z[1], R, cfg, au=au)
    s["units"] = n
    s["route2"] = route2("am", R, cfg, r1, top, score, z[0], z[1], cfg["band_am"], au=au)
    s["route2"]["paper_pool"] = cfg["paper_pool"]["am"]
    res["am"] = s
    log(f"AM done: R1 {s['r1']}")
    z, zs, au, n = route1_pb(cfg)
    s, r1, top, score = summarize("pb", z[0], z[1], R, cfg, au=au)
    s["units"] = n
    s2, r1s, _, _ = summarize("pb", zs[0], zs[1], R, cfg)
    s["sample_sd_version"] = {"r1": s2["r1"], "r1_pct": s2["r1_pct"], "comp_r1": s2["comp_r1"]}
    s["route2"] = route2("pb", R, cfg, r1, top, score, z[0], z[1], cfg["band_pb"], au=au)
    s["route2"]["paper_pool"] = cfg["paper_pool"]["pb"]
    res["pb"] = s
    log(f"PB done: R1 {s['r1']}")
    res["sec"] = round(time.time() - t0, 1)
    (TW / f"stats_{model}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"wrote {TW / f'stats_{model}.json'}")


if __name__ == "__main__":
    main(sys.argv[1])

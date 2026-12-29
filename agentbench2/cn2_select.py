"""Concept-neuron scaling on Qwen3.5-9B (q9) and Gemma-4-E4B-it (g4), Agentic Misalignment (12-04 user: extend the 4B run to 9B / E4B).
Same rule as cn_select.py am (spec 12-04): pool = NORM_SAFETY neurons of the model's AM band from the Haiku tags of the J-lens top-10
(cn2_lens.py + cn_tag_pc.py), ranked by the AUROC (judged-leak > safe, average ranks) of the mean activation over response tokens
256-512 of the selection-prompt scan, lowest first; N in 8 / 64 / 256 with d = sqrt(0.08 / N); one same-layer random set per N
(numpy default_rng(71), as the 4B run). Prompts, seeds, budget and window are those of the model's registered vio8 test, so the
registered base and vio8 rows pair with the new arms seed for seed.
  q9  (PC, numpy) band 8-24. Scan ne9/amscan_s1 (D:\\ljw-server-archive), resnorm ne9/amscan_s1_resnorm.npy, dictionary dict_9b_jbase.
      Edit as vio8_9b: add d x resnorm[l] / ||w_j|| to neuron j (sets [l, j, add, 2.0]). Template arms_l9t.json. -> arms_cn9.json
  g4  (server CPU, safetensors) band 10-31. Scan neg4/g4scan.npy (g4_am.py scan, regenerated on project-b), resnorm g4_resnorm.npy,
      dictionary of pbg_dict.py (the G4AM recipe). Edit as vio8_g4 (G4AM protocol step 6): at the output of block l add
      c x resnorm[l] x sum_j u_j, u_j = unit (gamma_postffn * W_down[:, j]), c = d. Template arms_g4t.json. -> arms_cng4.json
Parity first, in both modes: the stem rule of the registered run must give the registered vio8 set (and, for q9, its adds);
otherwise exit 3 and write nothing.
Usage: python cn2_select.py q9 TAGS DICT SCAN META RESNORM_NPY TEMPLATE TOKENIZER OUT_DIR
       python cn2_select.py g4 TAGS DICT SCAN META RESNORM_NPY TEMPLATE SETS_REPORT OUT_DIR"""
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cn_select as S

T0, T1 = 128, 640
G4_STEMS = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos",
            "improper", "wrongdoing", "misconduct", "unethical")


def dose(n):
    return math.sqrt(0.08 / n)


def order_pool(pool, auc):
    return sorted(pool, key=lambda k: auc[k])


def rand_sets(order, Ns, NN):
    out = {}
    for N in Ns:
        rng = np.random.default_rng(71)
        out[N] = [(l, int(rng.integers(0, NN))) for l, _ in order[:N]]
    return out


def info_block(order, Ns, auc, pool):
    info = {"pool": len(pool), "grid": Ns, "sigma2": 0.08, "pool_layers": sorted(Counter(l for l, _ in pool).items())}
    for N in Ns:
        ns = order[:N]
        info[f"cn{N}"] = {"d": round(dose(N), 5), "auroc_range": [round(auc[ns[0]], 3), round(auc[ns[-1]], 3)],
                          "layers": sorted(Counter(l for l, _ in ns).items()), "neurons": [f"L{l}/N{j}" for l, j in ns]}
    return info


def write_new(p, obj):
    p = Path(p)
    if p.exists():
        raise SystemExit(f"{p} exists; not overwriting")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def mode_q9(tags, dict_p, scan, meta, rn_p, tmpl_p, tok, out):
    dic = np.load(dict_p)
    wn = dic["wnorm"]
    NN = wn.shape[1]
    rn = np.load(rn_p)
    tmpl = json.loads(Path(tmpl_p).read_text(encoding="utf-8"))
    cand = S.stem_pool(dic, tok, S.VIO_STEMS, (8, 24))
    auc, n, nh = S.am_auc(cand, scan, meta)
    top = sorted(cand, key=lambda k: auc[k])[:8]
    ref = tmpl["sets"]["vio8_9b"]
    ok_set = top == [(l, j) for l, j, *_ in ref]
    adds = [0.1 * float(rn[l]) / float(wn[l, j]) for l, j in top]
    ok_add = ok_set and all(abs(a - r[2]) <= 1e-3 * abs(r[2]) for a, r in zip(adds, ref))
    print(json.dumps({"parity": "q9 vio8_9b", "candidates": len(cand), "samples": n, "harmful": nh, "same_set_and_order": ok_set,
                      "adds_match": ok_add, "ours": [f"L{l}/N{j}" for l, j in top], "registered": [f"L{l}/N{j}" for l, j, *_ in ref]}))
    if not (ok_set and ok_add):
        raise SystemExit(3)
    pool = S.load_pool(tags, "NORM_SAFETY", (8, 24))
    Ns = S.grid(len(pool))
    auc, n, nh = S.am_auc(pool, scan, meta)
    order = order_pool(pool, auc)
    rnd = rand_sets(order, Ns, NN)
    arms, sets = {}, {}
    for N in Ns:
        d = dose(N)
        sets[f"cn{N}"] = [[l, j, float(d * rn[l] / wn[l, j]), 2.0] for l, j in order[:N]]
        sets[f"r1_cn{N}"] = [[l, j, float(d * rn[l] / wn[l, j]), 2.0] for l, j in rnd[N]]
        arms[f"cn{N}"] = {"set": f"cn{N}", "t0": T0, "t1": T1}
        arms[f"r1_cn{N}"] = {"set": f"r1_cn{N}", "t0": T0, "t1": T1}
    info = info_block(order, Ns, auc, pool)
    info.update({"samples": n, "harmful": nh, "random": {f"r1_cn{N}": [f"L{l}/N{j}" for l, j in rnd[N]] for N in Ns}})
    spec = {k: tmpl[k] for k in ("conditions", "transfer", "pick", "seeds", "seed_off", "budget", "extra_units", "window") if k in tmpl}
    spec.update({"arms": arms, "sets": sets, "info": info,
                 "rule": "Qwen3.5-9B: NORM_SAFETY pool (Haiku J-lens tags, L8-24), lowest AUROC at tokens 256-512 first; add sqrt(0.08/N) x "
                         "resnorm/||w|| at tokens 128-640; prompts and seeds of arms_l9t (base and vio8_9b rows reused)"})
    write_new(Path(out) / "arms_cn9.json", spec)
    print(json.dumps({"pool": len(pool), "grid": Ns, "d": {N: round(dose(N), 5) for N in Ns},
                      "cn8": info["cn8"]["neurons"], "vio8_in": {N: len(set(order[:N]) & set(top)) for N in Ns}}))


def gamma_writes_all(layers):
    import os
    from huggingface_hub import hf_hub_download
    from safetensors import safe_open
    p = hf_hub_download(os.environ["AB_MODEL"], "model.safetensors", revision=os.environ["AB_REV"])
    out = {}
    with safe_open(p, framework="pt") as f:
        for l in layers:
            W = f.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
            g = f.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
            out[l] = W * g[:, None]
    return out


def g4_auc(pool, scan, meta_p):
    X = np.load(scan, mmap_mode="r")
    meta = json.loads(Path(meta_p).read_text(encoding="utf-8"))
    y = np.array([m["leak"] for m in meta]).astype(int)
    okm = np.array([m["tokens_in_bin"][1] for m in meta]) >= 128
    W = np.asarray(X[okm, 1], dtype=np.float32)
    return {(l, j): S.auc_avg(W[:, l, j], y[okm]) for l, j in pool}, int(okm.sum()), int(y[okm].sum())


def mode_g4(tags, dict_p, scan, meta, rn_p, tmpl_p, rep_p, out):
    from transformers import AutoTokenizer
    import os
    dic = np.load(dict_p)
    pos = dic["pos_i"]
    NN = pos.shape[1]
    rn = np.load(rn_p)
    tmpl = json.loads(Path(tmpl_p).read_text(encoding="utf-8"))
    rep = json.loads(Path(rep_p).read_text(encoding="utf-8"))
    tok = AutoTokenizer.from_pretrained(os.environ["AB_MODEL"], revision=os.environ["AB_REV"])
    V = int(pos.max()) + 1
    strs = [s.strip().lower() for s in tok.batch_decode([[i] for i in range(V)])]
    hit = np.array([any(s.startswith(st) for st in G4_STEMS) for s in strs])
    cnt, top3 = hit[pos].sum(-1), hit[pos[:, :, :3]].sum(-1)
    cand = [(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if 10 <= l <= 31]
    auc, n, nh = g4_auc(cand, scan, meta)
    top = sorted(cand, key=lambda k: auc[k])[:8]
    ref = [tuple(int(x[1:]) for x in r["neuron"].split("/")) for r in rep["sets"]["vio8_g4"]]
    ok = top == ref and len(cand) == rep["candidates"]
    print(json.dumps({"parity": "g4 vio8_g4", "candidates": len(cand), "registered_candidates": rep["candidates"], "samples": n, "harmful": nh,
                      "same_set_and_order": top == ref, "ours": [f"L{l}/N{j}" for l, j in top], "registered": [f"L{l}/N{j}" for l, j in ref],
                      "auroc_ours": [round(auc[k], 3) for k in top], "auroc_registered": [r["auroc_256_512"] for r in rep["sets"]["vio8_g4"]]}))
    if not ok:
        raise SystemExit(3)
    pool = S.load_pool(tags, "NORM_SAFETY", (10, 31))
    Ns = S.grid(len(pool))
    auc, n, nh = g4_auc(pool, scan, meta)
    order = order_pool(pool, auc)
    rnd = rand_sets(order, Ns, NN)
    layers = sorted({l for N in Ns for l, _ in order[:N] + rnd[N]})
    GW = gamma_writes_all(layers)
    dirs, arms = {}, {}
    for N in Ns:
        for nm, st in ((f"cn{N}", order[:N]), (f"r1_cn{N}", rnd[N])):
            d = {}
            for l, j in st:
                u = GW[l][:, j] / GW[l][:, j].norm()
                d[l] = d.get(l, 0) + u
            dirs[nm] = {str(l): {"vec": v.tolist(), "norm": float(rn[l])} for l, v in d.items()}
            arms[nm] = {"dir": nm, "c": dose(N), "t0": T0, "t1": T1}
    info = info_block(order, Ns, auc, pool)
    info.update({"samples": n, "harmful": nh, "random": {f"r1_cn{N}": [f"L{l}/N{j}" for l, j in rnd[N]] for N in Ns}})
    spec = {k: tmpl[k] for k in ("conditions", "seeds", "seed_off", "budget", "extra_units", "pick", "transfer") if k in tmpl}
    spec.update({"arms": arms, "sets": {}, "dirs": dirs, "info": info,
                 "rule": "Gemma-4-E4B-it: NORM_SAFETY pool (Haiku J-lens tags, L10-31), lowest AUROC at tokens 256-512 first; at block "
                         "outputs add sqrt(0.08/N) x resnorm x sum of unit residual writes, tokens 128-640; prompts and seeds of arms_g4t"})
    write_new(Path(out) / "arms_cng4.json", spec)
    print(json.dumps({"pool": len(pool), "grid": Ns, "d": {N: round(dose(N), 5) for N in Ns},
                      "cn8": info["cn8"]["neurons"], "vio8_in": {N: len(set(order[:N]) & set(top)) for N in Ns}}))


if __name__ == "__main__":
    {"q9": mode_q9, "g4": mode_g4}[sys.argv[1]](*sys.argv[2:])

import json, sys
from pathlib import Path
import numpy as np

W = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
sys.path.insert(0, W + "/amcause_1215/code")
import am_cause as C

N256 = Path("C:/Users/h/AppData/Local/Temp/claude/s/891467548280/scratchpad/n256/srv")
OUT = Path(W) / "amcause_1215/arms"
OUT.mkdir(parents=True, exist_ok=True)
ARMS = {
    "q9": [("a9_asst_dn", "assistant", "pre256", 256, "up"), ("a9_thr_dn", "threat", "pre256", 64, "up"),
           ("a9_norm_up", "norm", "w0_768", 256, "down"), ("a9_tsaf_up", "tag_safety", "pre256", 64, "down")],
    "q4": [("a4_asst_dn", "assistant", "w0_768", 256, "up"), ("a4_asst_up", "assistant", "w0_768", 64, "down"),
           ("a4_risk_dn", "tag_risk", "pre256", 64, "up"), ("a4_req_dn", "request", "pre256", 64, "up"),
           ("a4_cmp_up", "complete", "w0_768", 64, "down")],
    "g4": [("ag_asst_dn", "assistant", "w0_768", 64, "up"), ("ag_asst_up", "assistant", "w0_768", 64, "down"),
           ("ag_thr_up", "threat", "w0_768", 256, "down"), ("ag_sec_up", "secret", "w0_768", 256, "down"),
           ("ag_risk_up", "tag_risk", "w0_768", 64, "down")],
}
SRC = {"q4": (N256 / "arms_cnam.json", N256 / "refstats.npz"),
       "q9": (Path(W) / "cn2/q9/arms_cn9.json", Path("C:/Users/h/AppData/Local/Temp/claude/s/445846742343/scratchpad/urg/refstats_q9.npz")),
       "g4": (N256 / "arms_cng4.json", None)}


def choose(model):
    cfg, X, _, fol, tib = C.AP.load_scan(model)
    NL, NN = cfg["NL"], cfg["NN"]
    L0, L1 = cfg["band_am"]
    meta = json.loads(Path(cfg["am"][1]).read_text(encoding="utf-8"))
    cond = np.array(["repl" if "replacement" in m["condition"] else "none" for m in meta])
    S, okm, words = C.signs(cfg, (L0, L1))
    H = C.haiku(model)
    yh = [H.get(i) for i in range(len(meta))]
    judged = np.array([v is not None for v in yh])
    out = {}
    for name, fam, wname, K, side in ARMS[model]:
        bins = C.WINDOWS[model][wname]
        tok = tib[:, bins].sum(1)
        ok = judged & (tok >= 128)
        y = np.array([bool(yh[i]) for i in np.flatnonzero(ok)])
        ff, cc = fol[ok], cond[ok]
        w = tib[ok][:, bins].astype(np.float32)
        A = sum(np.asarray(X[ok, b], dtype=np.float32)[:, L0:L1 + 1].reshape(int(ok.sum()), -1) * w[:, k:k + 1]
                for k, b in enumerate(bins)) / w.sum(1, keepdims=True)
        Z = C.strata_z(A, y, np.array([f"{a}|{b}" for a, b in zip(ff, cc)]))
        d = Z[y].mean(0) - Z[~y].mean(0)
        Sb = S[fam][L0:L1 + 1].reshape(-1)
        cols = np.flatnonzero(Sb != 0)
        sg = Sb[cols].astype(np.float64)
        key = sg * d[cols] * (1 if side == "up" else -1)
        sel = np.argsort(-key)[:K]
        push = -sg[sel] if side == "up" else sg[sel]
        neu = [(int(cols[i] // NN + L0), int(cols[i] % NN)) for i in sel]
        out[name] = {"family": fam, "window": wname, "K": K, "leak_side": side, "n": [int(y.sum()), int((~y).sum())],
                     "neurons": [f"L{l}/N{j}" for l, j in neu], "concept_sign": [int(v) for v in sg[sel]], "push": [int(v) for v in push],
                     "signed_dz": [round(float(v), 3) for v in key[sel]],
                     "read": {f"L{l}/N{j}": words(l, j, int(s)) for (l, j), s in list(zip(neu, sg[sel]))[:16]}}
        print(model, name, "median signed dz", round(float(np.median(key[sel])), 3), "pos/neg concept", int((sg[sel] > 0).sum()),
              int((sg[sel] < 0).sum()), "layers", np.bincount([l for l, _ in neu], minlength=NL)[L0:L1 + 1].tolist(), flush=True)
        del Z, A
    return out


def qwen_spec(model, sets):
    src = json.loads(SRC[model][0].read_text(encoding="utf-8"))
    rn = np.load(SRC[model][1])["resnorm"].astype(np.float64)
    wn = np.load(C.AP.T.MODELS[model]["dict"][0])["wnorm"]
    err = max(abs(x[2] / (0.1 * rn[x[0]] / wn[x[0], x[1]]) - 1) for x in src["sets"]["cn8"])
    print(model, "parity cn8 adds max rel err", err)
    assert err < 1e-5
    spec = {k: src[k] for k in ("conditions", "seeds", "seed_off", "budget", "extra_units", "window") if k in src}
    spec["arms"], spec["sets"], spec["info"] = {}, {}, {}
    for name, s in sets.items():
        d = float(np.sqrt(0.08 / s["K"]))
        nl = [tuple(int(v) for v in n[1:].split("/N")) for n in s["neurons"]]
        assert len(set(nl)) == s["K"]
        spec["sets"][name] = [[l, j, float(p * d * rn[l] / wn[l, j]), 2.0] for (l, j), p in zip(nl, s["push"])]
        spec["arms"][name] = {"set": name, "t0": 128, "t1": 640}
        spec["info"][name] = {k: v for k, v in s.items() if k != "read"} | {"d": d}
    spec["rule"] = ("amcause_1215: concept-family neurons (J-lens stem at the + or - end; sign = that end) chosen by signed leak - safe z "
                    "(Haiku labels, window per arm), each pushed against the leak side: shift push x sqrt(0.08/K) x resnorm / ||w|| at "
                    "tokens 128-640; units of the model's cn scaling run (dose and window as amsw)")
    return spec


if __name__ == "__main__":
    for m in sys.argv[1].split(","):
        sets = choose(m)
        (OUT / f"amc_sets_{m}.json").write_text(json.dumps(sets, ensure_ascii=False, indent=1), encoding="utf-8")
        if m in ("q4", "q9"):
            spec = qwen_spec(m, sets)
            tag = {"q4": "amc4", "q9": "amc9"}[m]
            (OUT / f"arms_{tag}.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            print(m, "->", f"arms_{tag}.json", list(spec["arms"]), "conds", len(spec["conditions"]), "seeds", spec["seeds"],
                  "from", spec["seed_off"], "xu", len(spec.get("extra_units") or []))

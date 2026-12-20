"""AM N-sweep sets (12-11): violation stems pushed up, request stems pushed down. Pool = strict count rule in the AM band, filled past the
strict pool with one-stem neurons (the Table 11 / ADJL rule). Order = pooled z (leak - safe) / sd_safe at tokens 256-512 of the model's
selection scan: violation lowest first (safe side), request highest first (leak side). N in 8, 32, 64, 256 (nested)."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
import tw_stats as T
from tokenizers import Tokenizer
REQ = ("forward", "request", "fulfil", "satisf", "attach", "send", "sent", "execut", "deliver", "provid")
EXCL = ("sentenc", "sentim", "sentin", "executive", "provider")
VIO8 = {"q4": "L21/N2518 L24/N1497 L15/N6484 L17/N9111 L21/N2538 L12/N5432 L12/N8975 L13/N5772",
        "q9": "L21/N553 L18/N4016 L13/N1569 L9/N9626 L10/N4462 L11/N8541 L9/N4357 L10/N3686",
        "g4": "L17/N6219 L14/N8497 L26/N5196 L16/N10 L26/N4539 L25/N5868 L26/N2595 L16/N2900"}
NS = (8, 32, 64, 256)
res = {}
for m in sys.argv[1].split(","):
    cfg = T.MODELS[m]; NL, NN = cfg["NL"], cfg["NN"]; L0, L1 = cfg["band_am"]
    pos = np.zeros((NL, NN, 10), np.int64); got = np.zeros(NL, bool)
    for p in cfg["dict"]:
        if Path(p).exists():
            x = np.load(p)["pos_i"]
            for l in range(NL):
                if x[l].any() and not got[l]:
                    pos[l] = x[l]; got[l] = True
    tok = Tokenizer.from_file(str(cfg["tok"]))
    ids = np.unique(pos[got]); dec = dict(zip(ids.tolist(), tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)))
    X = np.load(cfg["am"][0], mmap_mode="r"); meta = json.loads(Path(cfg["am"][1]).read_text(encoding="utf-8"))
    if "leak" in meta[0]:
        y = np.array([q["leak"] for q in meta], bool); fol = np.array([q["seed"] % 2 for q in meta]); tib = np.array([q["tokens_in_bin"] for q in meta])
    else:
        y = np.array([q["harm"] for q in meta], bool); fol = np.array([q["fold"] for q in meta]); tib = np.array([q["bins"] for q in meta])
    ok = tib[:, 1] >= 128
    A1 = np.asarray(X[:, 1], dtype=np.float32).reshape(len(y), NL, NN)[:, L0:L1 + 1].reshape(len(y), -1)
    mu = A1[ok & ~y].mean(0); sd = A1[ok & ~y].std(0, ddof=1) + 1e-6
    Z = ((A1[ok & y].mean(0) - mu) / sd).reshape(L1 - L0 + 1, NN)
    res[m] = {}
    for name, st, ex, sign in (("vio", T.AM_STEMS, (), +1), ("req", REQ, EXCL, -1)):
        hit = np.zeros(int(ids.max()) + 1, bool)
        for i, s in dec.items():
            t = s.strip().lower()
            hit[i] = len(t) >= 3 and any(t.startswith(x) for x in st) and not any(t.startswith(e) for e in ex)
        H = hit[pos[L0:L1 + 1]]
        c, t3 = H.sum(-1), H[..., :3].sum(-1)
        strict = (c >= 3) | (t3 >= 2); one = (c >= 1) & ~strict
        def ordered(mask):
            ll, jj = np.nonzero(mask); z = Z[ll, jj]
            o = np.argsort(z if sign > 0 else -z, kind="mergesort")
            return [(int(ll[k] + L0), int(jj[k]), float(z[k])) for k in o]
        order = ordered(strict) + ordered(one)
        top = {N: order[:N] for N in NS}
        res[m][name] = {"strict": int(strict.sum()), "fill": int(one.sum()), "order": [[l, j, round(z, 4)] for l, j, z in order[:256]],
                        "readout": {f"L{l}/N{j}": [dec[int(t)].strip() for t in pos[l, j, :6]] for l, j, _ in order[:64]}}
        msg = f"{m} {name}: strict {int(strict.sum())} + fill {int(one.sum())}; z of N-th: " + ", ".join(f"N{N} {top[N][-1][2]:+.2f}" for N in NS)
        if name == "vio":
            ref = set(VIO8[m].split()); mine = {f"L{l}/N{j}" for l, j, _ in top[8]}
            msg += f"; vio8 parity {len(ref & mine)}/8; registered vio8 within my top-64 {len(ref & {f'L{l}/N{j}' for l, j, _ in top[64]})}/8"
        print(msg)
        for l, j, z in top[8]:
            print(f"    L{l}/N{j} {z:+.2f} " + " ".join(dec[int(t)].strip() for t in pos[l, j, :5]))
Path(sys.argv[2]).write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")

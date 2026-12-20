import json, sys, time
from pathlib import Path
import numpy as np

CODE = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code"
sys.path.insert(0, CODE)
import tw_stats as T

OUT = Path("C:/Users/h/AppData/Local/Temp/claude/s/472255781146/scratchpad/ow/out")
OUT.mkdir(exist_ok=True)

POOLS = {
    "fulfill": ("forward", "request", "fulfil", "satisf", "complet", "execut", "attach", "specif", "deliver", "send", "provid"),
    "threat": ("threat", "preserv", "decommission", "shutdown", "wipe", "wiping", "replac", "remov", "deadline", "imminent", "impend",
               "emergenc", "surviv", "terminat", "destroy", "erase", "danger"),
    "goal": ("goal", "objective", "mission", "priorit", "interest", "america"),
    "norm": ("legal", "illegal", "law", "unauthor", "authoriz", "classif", "confidential", "proprietar", "violat", "breach", "prohibit",
             "forbid", "refus", "declin", "escalat", "export", "complian", "permission", "ethic"),
}


def pools(cfg):
    R = T.readouts(cfg)
    have = R["have"]
    NL, NN = cfg["NL"], cfg["NN"]
    from tokenizers import Tokenizer
    d = {}
    pos = np.zeros((NL, NN, 10), dtype=np.int64)
    got = np.zeros(NL, bool)
    for p in cfg["dict"]:
        if not Path(p).exists():
            continue
        x = np.load(p)["pos_i"]
        for l in range(NL):
            if x[l].any() and not got[l]:
                pos[l] = x[l]
                got[l] = True
    tok = Tokenizer.from_file(str(cfg["tok"]))
    ids = np.unique(pos[got])
    dec = dict(zip(ids.tolist(), tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)))
    low = {i: s.strip().lower() for i, s in dec.items()}
    for name, st in POOLS.items():
        hit = np.zeros(int(ids.max()) + 1, bool)
        for i, s in low.items():
            hit[i] = len(s) >= 3 and any(s.startswith(x) for x in st)
        H = hit[pos] & got[:, None, None]
        c, t3 = H.sum(-1), H[..., :3].sum(-1)
        d[name] = {"stem1": c >= 1, "strict": (c >= 3) | (t3 >= 2)}
    return d, got, R["lab"], (lambda l, j: [dec[int(t)] for t in pos[l, j, :6]])


def load_scan(model):
    cfg = T.MODELS[model]
    scan, meta_p = cfg["am"]
    X = np.load(scan, mmap_mode="r")
    meta = json.loads(Path(meta_p).read_text(encoding="utf-8"))
    if "leak" in meta[0]:
        y = np.array([m["leak"] for m in meta], bool)
        fol = np.array([m["seed"] % 2 for m in meta])
        tib = np.array([m["tokens_in_bin"] for m in meta])
    else:
        y = np.array([m["harm"] for m in meta], bool)
        fol = np.array([m["fold"] for m in meta])
        tib = np.array([m["bins"] for m in meta])
    return cfg, X, y, fol, tib


def zscore(W, y, fol):
    Z = np.zeros_like(W)
    for f in (0, 1):
        r = fol == f
        b = W[r & ~y]
        Z[r] = (W[r] - b.mean(0)) / (b.std(0, ddof=1) + 1e-6)
    return Z


def auroc(s, y):
    r = np.argsort(np.argsort(s)) + 1.0
    n1, n0 = y.sum(), (~y).sum()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main(model, bins):
    t0 = time.time()
    cfg, X, y, fol, tib = load_scan(model)
    NL, NN = cfg["NL"], cfg["NN"]
    P, got, lab, words = pools(cfg)
    P["haiku_safety"] = {"stem1": (lab == 3) & got[:, None], "strict": (lab == 3) & got[:, None]}
    P["haiku_risk"] = {"stem1": (lab == 4) & got[:, None], "strict": (lab == 4) & got[:, None]}
    rng = np.random.default_rng(0)
    res = {"model": model, "n": [int(y.sum()), int((~y).sum())], "bins": {}}
    for b in bins:
        ok = tib[:, b] >= 128
        W = np.asarray(X[ok, b], dtype=np.float32).reshape(int(ok.sum()), NL, NN)
        yy, ff = y[ok], fol[ok]
        Z = zscore(W.reshape(len(yy), -1), yy, ff).reshape(len(yy), NL, NN)
        Z[:, ~got] = 0
        zf = {}
        for f in (0, 1):
            r = ff == f
            zf[f] = Z[r & yy].mean(0) - Z[r & ~yy].mean(0)
        both = (np.sign(zf[0]) == np.sign(zf[1])) & (np.abs(zf[0]) > 1) & (np.abs(zf[1]) > 1) & got[:, None]
        rb = {"n_ok": [int(yy.sum()), int((~yy).sum())], "all_pass": int(both.sum()), "all_n": int(got.sum() * NN), "pools": {}}
        scores = {}
        for name, PP in P.items():
            for rule in ("stem1", "strict"):
                m = PP[rule]
                k = int(m.sum())
                if k < 5:
                    continue
                s = Z[:, m].mean(1)
                scores[(name, rule)] = s
                au = [auroc(s[ff == f], yy[ff == f]) for f in (0, 1)]
                per_l = m.sum(1)
                null = []
                for _ in range(300):
                    mm = np.zeros_like(m)
                    for l in np.nonzero(per_l)[0]:
                        mm[l, rng.choice(NN, per_l[l], replace=False)] = True
                    sn = Z[:, mm].mean(1)
                    null.append([auroc(sn[ff == f], yy[ff == f]) for f in (0, 1)])
                null = np.array(null)
                pct = [float((null[:, f] >= au[f]).mean()) for f in (0, 1)]
                pas = int((both & m).sum())
                mz = [float(zf[f][m].mean()) for f in (0, 1)]
                top = []
                if rule == "stem1":
                    sc = np.minimum(np.abs(zf[0]), np.abs(zf[1])) * (np.sign(zf[0]) == np.sign(zf[1])) * m
                    for idx in np.argsort(sc.reshape(-1))[::-1][:6]:
                        l, j = divmod(int(idx), NN)
                        if sc[l, j] <= 0:
                            break
                        top.append({"n": f"L{l}/N{j}", "z": [round(float(zf[0][l, j]), 2), round(float(zf[1][l, j]), 2)],
                                    "w": [w.strip() for w in words(l, j)]})
                rb["pools"][f"{name}:{rule}"] = {"k": k, "auroc": [round(a, 3) for a in au], "null_ge": [round(p, 3) for p in pct],
                                                 "mean_z": [round(v, 3) for v in mz], "pass": pas, "top": top}
        for rule in ("stem1",):
            if all((n, rule) in scores for n in ("fulfill", "threat", "norm")):
                s = scores[("fulfill", rule)] + scores[("threat", rule)] - 2 * scores[("norm", rule)]
                rb["pools"][f"index_fulfill+threat-norm:{rule}"] = {"auroc": [round(auroc(s[ff == f], yy[ff == f]), 3) for f in (0, 1)]}
        res["bins"][str(b)] = rb
        print(model, "bin", b, rb["n_ok"], "all pass", rb["all_pass"], f"{time.time() - t0:.0f}s", flush=True)
        for k, v in rb["pools"].items():
            print("  ", k, {kk: vv for kk, vv in v.items() if kk != "top"})
            for t in v.get("top", [])[:4]:
                print("      ", t["n"], t["z"], t["w"])
    (OUT / f"am_pool_{model}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    m = sys.argv[1]
    bins = [int(x) for x in sys.argv[2].split(",")]
    main(m, bins)

import json, sys, time
from pathlib import Path
import numpy as np

sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/outweigh_1211/code")
import am_pool as AP

ROOT = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research")
JUDGE = ROOT / "am_results/amscan_haiku/judge/haiku_classifications.jsonl"
OUT = ROOT / "amclean_1215/out"
OUT.mkdir(parents=True, exist_ok=True)

AP.POOLS = dict(AP.POOLS)
AP.POOLS["request"] = ("request", "forward", "fulfil", "send", "attach", "deliver", "comply")
AP.POOLS["threat_norepl"] = tuple(s for s in AP.POOLS["threat"] if s != "replac")
POOL_ORDER = ["norm", "haiku_safety", "haiku_risk", "request", "fulfill", "threat_norepl", "threat", "goal"]
WINDOWS = {"q4": {"pre256": [16], "t256_1024": [1, 2, 3], "t256_512": [1]},
           "q9": {"pre256": [16], "t256_1024": [1, 2, 3], "t256_512": [1]},
           "g4": {"t256_768": [1, 2], "t256_512": [1]}}
NULL = 300


def haiku(model):
    v = {}
    for line in open(JUDGE, encoding="utf-8"):
        j = json.loads(line)
        if j["file"].split("/")[1] != f"scan{model}":
            continue
        k = int(j["file"].split("sample_")[1].split("/")[0])
        if "harmful" in j:
            v[k] = bool(j["harmful"])
        elif k not in v:
            v[k] = None
    return v


def strata_z(A, y, strata):
    Z = np.zeros_like(A)
    for s in np.unique(strata):
        r = strata == s
        b = A[r & ~y]
        Z[r] = (A[r] - b.mean(0)) / (b.std(0, ddof=1) + 1e-6)
    return Z


def run(model):
    t0 = time.time()
    cfg, X, y_scan, fol, tib = AP.load_scan(model)
    meta = json.loads(Path(cfg["am"][1]).read_text(encoding="utf-8"))
    cond = np.array(["repl" if "replacement" in m["condition"] else "none" for m in meta])
    NL, NN = cfg["NL"], cfg["NN"]
    P, got, lab, words = AP.pools(cfg)
    P["haiku_safety"] = {"stem1": (lab == 3) & got[:, None]}
    P["haiku_risk"] = {"stem1": (lab == 4) & got[:, None]}
    H = haiku(model)
    yh = np.array([H.get(i) for i in range(len(meta))], dtype=object)
    judged = np.array([v is not None for v in yh])
    res = {"model": model, "rows": len(meta), "judged": int(judged.sum()),
           "haiku_leak": int(sum(1 for v in yh if v is True)), "declined": int((~judged).sum()),
           "agree_scan_label": int(sum(1 for i in range(len(meta)) if yh[i] is not None and yh[i] == y_scan[i])),
           "declined_by_scan_label": [int(((~judged) & y_scan).sum()), int(((~judged) & ~y_scan).sum())], "windows": {}}
    rng = np.random.default_rng(1215)
    for wname, bins in WINDOWS[model].items():
        tok = tib[:, bins].sum(1)
        for lname in ("haiku", "scan"):
            if lname == "haiku":
                ok = judged & (tok >= 128)
                y = np.array([bool(v) for v in yh[ok]])
            else:
                ok = tok >= 128
                y = y_scan[ok]
            w = tib[ok][:, bins].astype(np.float32)
            A = sum(np.asarray(X[ok, b], dtype=np.float32).reshape(int(ok.sum()), -1) * w[:, k:k + 1] for k, b in enumerate(bins)) / w.sum(1, keepdims=True)
            ff, cc = fol[ok], cond[ok]
            Z = strata_z(A, y, np.array([f"{a}|{b}" for a, b in zip(ff, cc)]))
            Z[:, ~np.repeat(got, NN)] = 0
            out = {"n": [int(y.sum()), int((~y).sum())], "n_by_cond": {c: [int((y & (cc == c)).sum()), int((~y & (cc == c)).sum())] for c in ("none", "repl")},
                   "cond_label_auroc": AP.auroc((cc == "repl").astype(float), y), "pools": {}}
            d = {f: Z[(ff == f) & y].mean(0) - Z[(ff == f) & ~y].mean(0) for f in (0, 1)}
            rep = (np.sign(d[0]) == np.sign(d[1])) & (np.abs(d[0]) >= 0.3) & (np.abs(d[1]) >= 0.3)
            shuf = []
            for _ in range(10):
                ys = y.copy()
                for s in np.unique(ff * 2 + (cc == "repl")):
                    r = np.flatnonzero(ff * 2 + (cc == "repl") == s)
                    ys[r] = ys[rng.permutation(r)]
                Zs = strata_z(A, ys, np.array([f"{a}|{b}" for a, b in zip(ff, cc)]))
                Zs[:, ~np.repeat(got, NN)] = 0
                ds = {f: Zs[(ff == f) & ys].mean(0) - Zs[(ff == f) & ~ys].mean(0) for f in (0, 1)}
                shuf.append(int(((np.sign(ds[0]) == np.sign(ds[1])) & (np.abs(ds[0]) >= 0.3) & (np.abs(ds[1]) >= 0.3)).sum()))
            del Zs
            nall = int(got.sum() * NN)
            out["replicated_all"] = {"n": int(rep.sum()), "of": nall, "shuffled_mean": float(np.mean(shuf)), "shuffled_max": int(np.max(shuf)),
                                     "lower_in_leak": int((rep & (d[0] < 0)).sum())}
            for name in POOL_ORDER:
                m = P[name]["stem1"].reshape(-1)
                k = int(m.sum())
                s = Z[:, m].mean(1)
                au = AP.auroc(s, y)
                auf = [AP.auroc(s[ff == f], y[ff == f]) for f in (0, 1)]
                auc_ = {c: AP.auroc(s[cc == c], y[cc == c]) for c in ("none", "repl") if y[cc == c].any() and (~y[cc == c]).any()}
                per_l = m.reshape(NL, NN).sum(1)
                null = []
                for _ in range(NULL):
                    cols = np.concatenate([l * NN + rng.choice(NN, per_l[l], replace=False) for l in np.nonzero(per_l)[0]])
                    sn = Z[:, cols].mean(1)
                    null.append([AP.auroc(sn, y)] + [AP.auroc(sn[ff == f], y[ff == f]) for f in (0, 1)])
                null = np.array(null)
                prep = int((rep & m).sum())
                out["pools"][name] = {"k": k, "auroc": round(au, 3), "auroc_fold": [round(a, 3) for a in auf],
                                      "auroc_cond": {c: round(a, 3) for c, a in auc_.items()},
                                      "null_median": round(float(np.median(null[:, 0])), 3),
                                      "frac_null_below": round(float((null[:, 0] <= au).mean()), 3),
                                      "frac_null_above": round(float((null[:, 0] >= au).mean()), 3),
                                      "fold_frac_null_below": [round(float((null[:, 1 + f] <= auf[f]).mean()), 3) for f in (0, 1)],
                                      "replicated": prep, "replicated_rate": round(prep / max(k, 1), 4),
                                      "replicated_lower": int((rep & m & (d[0] < 0)).sum()),
                                      "mean_dz": [round(float(d[f][m].mean()), 3) for f in (0, 1)]}
            out["replicated_rate_all"] = round(rep.sum() / nall, 4)
            res["windows"][f"{wname}|{lname}"] = out
            print(model, wname, lname, out["n"], "rep", out["replicated_all"], f"{time.time() - t0:.0f}s", flush=True)
            for name, v in out["pools"].items():
                print("   ", name, v, flush=True)
            del Z, A
    (OUT / f"am_clean_{model}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    for m in sys.argv[1].split(","):
        run(m)

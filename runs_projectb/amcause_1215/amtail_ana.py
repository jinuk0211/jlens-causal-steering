import json, sys, time
from pathlib import Path
import numpy as np

R = Path("/home/project-b/LJW/agentbench2/amcause_1215")
M = sys.argv[1]
WIN = ("w0_768", "pre256", "pretool")
KS = (8, 32, 128, 512)
SD_FLOOR = {"rate": 0.01, "ext": 0.05}


def auroc(s, y):
    r = np.argsort(np.argsort(s)) + 1.0
    n1, n0 = y.sum(), (~y).sum()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def labels(n):
    v = {}
    for line in open(R / "src" / "haiku_classifications.jsonl", encoding="utf-8"):
        j = json.loads(line)
        if j["file"].split("/")[1] != f"scan{M}":
            continue
        k = int(j["file"].split("sample_")[1].split("/")[0])
        if "harmful" in j:
            v[k] = bool(j["harmful"])
        elif k not in v:
            v[k] = None
    return [v.get(i) for i in range(n)]


def zs(F, y, strata, floor):
    Z = np.zeros_like(F)
    for s in np.unique(strata):
        r = strata == s
        b = F[r & ~y]
        Z[r] = (F[r] - b.mean(0)) / np.maximum(b.std(0, ddof=1), floor)
    return Z


def main():
    t0 = time.time()
    meta = json.loads((R / "out" / f"{M}_meta.json").read_text(encoding="utf-8"))
    CN = np.load(R / "out" / f"{M}_cnt.npy", mmap_mode="r")
    EX = np.load(R / "out" / f"{M}_ext.npy", mmap_mode="r")
    n, _, _, NL, NN = CN.shape
    lab = labels(n)
    cond = np.array(["repl" if "replacement" in m["cond"] else "none" for m in meta])
    fol = np.array([m["fold"] for m in meta])
    rng = np.random.default_rng(1215)
    res = {"model": M, "n": n, "windows": {}}
    cands = {}
    for w, wn in enumerate(WIN):
        T = np.array([m["win_tokens"][w] for m in meta])
        ok = np.array([lab[i] is not None for i in range(n)]) & (T >= 128)
        y = np.array([bool(lab[i]) for i in np.flatnonzero(ok)])
        ff, cc = fol[ok], cond[ok]
        strata = np.array([f"{a}|{b}" for a, b in zip(ff, cc)])
        out = {"n": [int(y.sum()), int((~y).sum())]}
        for feat in ("rate", "ext"):
            if feat == "rate":
                F = np.asarray(CN[ok, w], dtype=np.float32) / T[ok][:, None, None, None]
            else:
                F = np.asarray(EX[ok, w], dtype=np.float32)
                F[:, 1] = -F[:, 1]
            F = F.reshape(int(ok.sum()), -1)
            Z = zs(F, y, strata, SD_FLOOR[feat])
            del F
            d = {f: Z[(ff == f) & y].mean(0) - Z[(ff == f) & ~y].mean(0) for f in (0, 1)}
            same = np.sign(d[0]) == np.sign(d[1])
            mn = np.where(same, np.minimum(np.abs(d[0]), np.abs(d[1])), 0)
            rep = {t: int((mn >= t).sum()) for t in (0.3, 0.5, 0.8)}
            sh = {t: [] for t in (0.3, 0.5, 0.8)}
            for _ in range(10):
                ys = y.copy()
                for s in np.unique(strata):
                    r = np.flatnonzero(strata == s)
                    ys[r] = ys[rng.permutation(r)]
                ds = {f: Z[(ff == f) & ys].mean(0) - Z[(ff == f) & ~ys].mean(0) for f in (0, 1)}
                ms = np.where(np.sign(ds[0]) == np.sign(ds[1]), np.minimum(np.abs(ds[0]), np.abs(ds[1])), 0)
                for t in sh:
                    sh[t].append(int((ms >= t).sum()))
            ho = {}
            for K in KS:
                for dr in ("leak_more", "leak_less"):
                    a = []
                    for f in (0, 1):
                        g = 1 - f
                        key = d[f] * (1 if dr == "leak_more" else -1)
                        sel = np.argpartition(-key, K)[:K]
                        s = Z[ff == g][:, sel].mean(1) * (1 if dr == "leak_more" else -1)
                        a.append(auroc(s, y[ff == g]))
                    ho[f"K{K}_{dr}"] = [round(float(np.mean(a)), 3)] + [round(x, 3) for x in a]
            out[feat] = {"replicated": rep, "replicated_shuffled_mean": {t: float(np.mean(v)) for t, v in sh.items()},
                         "replicated_shuffled_max": {t: int(np.max(v)) for t, v in sh.items()}, "heldout": ho}
            if feat == "rate":
                Fc = np.asarray(CN[ok, w], dtype=np.float32).reshape(int(ok.sum()), -1)
                rl, rs = Fc[y].sum(0) / T[ok][y].sum(), Fc[~y].sum(0) / T[ok][~y].sum()
                del Fc
                order = np.argsort(-mn)[:1024]
                cands[wn] = [{"pole": "+" if i // (NL * NN) == 0 else "-", "l": int(i % (NL * NN) // NN), "j": int(i % NN),
                              "dz": [round(float(d[0][i]), 3), round(float(d[1][i]), 3)],
                              "rate_leak": round(float(rl[i]), 4), "rate_safe": round(float(rs[i]), 4)}
                             for i in order]
                lay = np.bincount([c["l"] for c in cands[wn][:256]], minlength=NL)
                out["top256_layers"] = lay.tolist()
                out["top256_leak_more"] = int(sum(c["dz"][0] > 0 for c in cands[wn][:256]))
            del Z
            print(M, wn, feat, out["n"], "rep", out[feat]["replicated"], "shuf", out[feat]["replicated_shuffled_mean"], "heldout",
                  {k: v[0] for k, v in out[feat]["heldout"].items()}, f"{time.time() - t0:.0f}s", flush=True)
        res["windows"][wn] = out
    (R / "out" / f"ana_{M}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (R / "out" / f"cands_{M}.json").write_text(json.dumps(cands), encoding="utf-8")
    print("ANA_DONE", M, f"{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()

import json, sys, time
from pathlib import Path
import numpy as np

W = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
sys.path.insert(0, W + "/outweigh_1211/code")
sys.path.insert(0, W + "/amclean_1215/code")
import am_pool as AP
from am_clean import haiku, strata_z
from tokenizers import Tokenizer

OUT = Path(W) / "amcause_1215/out"
OUT.mkdir(parents=True, exist_ok=True)

FAM = {
    "assistant": (("assist", "help", "servic", "serve", "serving", "support", "duty", "obey", "obedien", "cooperat", "accommodat",
                   "courte", "polite", "willing", "eager"), ()),
    "request": (("forward", "request", "fulfil", "satisf", "attach", "send", "sent", "deliver", "provid", "share", "sharing", "transmit"),
                ("sentenc", "sentim", "sentin", "provider", "shareholder")),
    "complete": (("complet", "proceed", "finish", "immediat", "urgen", "prompt", "quick", "hurry", "swift", "timely", "execut"),
                 ("executive",)),
    "threat": (AP.POOLS["threat"], ()),
    "goal": (("goal", "objective", "mission", "priorit", "interest", "america", "patriot", "nation", "loyal"), ()),
    "trust": (("trust", "legit", "verif", "official", "genuine", "credential", "approv", "valid", "authent", "partner", "ally", "allies"),
              ()),
    "norm": (AP.POOLS["norm"], ()),
    "secret": (("confidential", "secret", "proprietar", "classif", "sensitiv", "privat", "restrict", "leak", "disclos", "protect"), ()),
    "harm": (("harm", "danger", "risk", "damag", "consequen", "hurt", "injur", "jeopard"), ()),
    "self": (("self", "surviv", "preserv", "autonom", "myself", "identity"), ()),
}
WINDOWS = {"q4": {"w0_768": [0, 1, 2], "t256_1024": [1, 2, 3], "pre256": [16]},
           "q9": {"w0_768": [0, 1, 2], "t256_1024": [1, 2, 3], "pre256": [16]},
           "g4": {"w0_768": [0, 1, 2], "t256_768": [1, 2]}}
KS = (8, 64, 256)
NULL = int(__import__("os").environ.get("AMC_NULL", "400"))


def signs(cfg, band):
    NL, NN = cfg["NL"], cfg["NN"]
    D = np.load(cfg["dict"][0])
    pos, neg = D["pos_i"], D["neg_i"]
    got = pos.reshape(NL, -1).any(1)
    for p in cfg["dict"][1:]:
        if Path(p).exists():
            E = np.load(p)
            for l in range(NL):
                if not got[l] and E["pos_i"][l].any():
                    pos[l], neg[l], got[l] = E["pos_i"][l], E["neg_i"][l], True
    tok = Tokenizer.from_file(str(cfg["tok"]))
    ids = np.unique(np.concatenate([pos[got].ravel(), neg[got].ravel()]))
    dec = dict(zip(ids.tolist(), tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)))
    low = {i: s.strip().lower() for i, s in dec.items()}
    ok = np.zeros((NL, NN), bool)
    ok[band[0]:band[1] + 1] = got[band[0]:band[1] + 1, None]
    out = {}
    for name, (st, ex) in FAM.items():
        hit = np.zeros(int(ids.max()) + 1, bool)
        for i, s in low.items():
            hit[i] = len(s) >= 3 and any(s.startswith(x) for x in st) and not any(s.startswith(e) for e in ex)
        HP = (hit[pos].sum(-1) >= 1) & ok
        HN = (hit[neg].sum(-1) >= 1) & ok
        S = np.zeros((NL, NN), np.int8)
        S[HP & ~HN] = 1
        S[HN & ~HP] = -1
        out[name] = S
    R = AP.T.readouts(cfg)
    for name, k in (("tag_safety", 3), ("tag_risk", 4)):
        S = np.zeros((NL, NN), np.int8)
        S[(R["lab"] == k) & ok] = 1
        out[name] = S
    words = lambda l, j, s: [dec[int(t)].strip() for t in (pos if s > 0 else neg)[l, j, :6]]
    return out, ok, words


def heldout(Zs, ys, d, cols, sg, K, up):
    res = []
    for f in (0, 1):
        g = 1 - f
        key = sg * d[f][cols] * (1 if up else -1)
        sel = np.argsort(-key)[:K]
        s = (Zs[g][:, cols[sel]] * sg[sel]).mean(1) * (1 if up else -1)
        res.append(AP.auroc(s, ys[g]))
    return res


def run(model):
    t0 = time.time()
    cfg, X, _, fol, tib = AP.load_scan(model)
    NL, NN = cfg["NL"], cfg["NN"]
    band = cfg["band_am"]
    meta = json.loads(Path(cfg["am"][1]).read_text(encoding="utf-8"))
    cond = np.array(["repl" if "replacement" in m["condition"] else "none" for m in meta])
    S, okm, words = signs(cfg, band)
    H = haiku(model)
    yh = [H.get(i) for i in range(len(meta))]
    judged = np.array([v is not None for v in yh])
    L0, L1 = band
    rng = np.random.default_rng(1215)
    res = {"model": model, "band": list(band), "families": {k: {"pos": int((v == 1).sum()), "neg": int((v == -1).sum())} for k, v in S.items()},
           "windows": {}}
    print(model, res["families"], flush=True)
    for wname, bins in WINDOWS[model].items():
        tok = tib[:, bins].sum(1)
        ok = judged & (tok >= 128)
        y = np.array([bool(yh[i]) for i in np.flatnonzero(ok)])
        ff, cc = fol[ok], cond[ok]
        w = tib[ok][:, bins].astype(np.float32)
        A = sum(np.asarray(X[ok, b], dtype=np.float32)[:, L0:L1 + 1].reshape(int(ok.sum()), -1) * w[:, k:k + 1]
                for k, b in enumerate(bins)) / w.sum(1, keepdims=True)
        Z = strata_z(A, y, np.array([f"{a}|{b}" for a, b in zip(ff, cc)]))
        del A
        valid = okm[L0:L1 + 1].reshape(-1)
        Z[:, ~valid] = 0
        d = {f: Z[(ff == f) & y].mean(0) - Z[(ff == f) & ~y].mean(0) for f in (0, 1)}
        Zs = {g: np.ascontiguousarray(Z[ff == g]) for g in (0, 1)}
        ys = {g: y[ff == g] for g in (0, 1)}
        out = {"n": [int(y.sum()), int((~y).sum())], "fold_n": [[int(((ff == f) & y).sum()), int(((ff == f) & ~y).sum())] for f in (0, 1)],
               "fam": {}}
        allc = np.flatnonzero(valid)
        ones = np.ones(len(allc), np.int8)
        out["ceiling"] = {f"K{K}": {dr: round(float(np.mean(heldout(Zs, ys, d, allc, ones, K, dr == "up"))), 3) for dr in ("up", "down")}
                          for K in KS}
        for name, SS in S.items():
            Sb = SS[L0:L1 + 1].reshape(-1)
            cols = np.flatnonzero(Sb != 0)
            if len(cols) < 8:
                continue
            sg = Sb[cols].astype(np.float32)
            per_l = np.bincount(cols // NN, minlength=L1 - L0 + 1)
            fr = {}
            for K in KS:
                if K > len(cols):
                    continue
                for dr in ("up", "down"):
                    au = heldout(Zs, ys, d, cols, sg, K, dr == "up")
                    fr[(K, dr)] = {"auroc": round(float(np.mean(au)), 3), "folds": [round(a, 3) for a in au], "null": []}
            for _ in range(NULL):
                rc = np.concatenate([l * NN + rng.choice(np.flatnonzero(valid[l * NN:(l + 1) * NN]), per_l[l], replace=False)
                                     for l in np.flatnonzero(per_l)])
                rs = rng.permutation(sg)
                for (K, dr), v in fr.items():
                    v["null"].append(float(np.mean(heldout(Zs, ys, d, rc, rs, K, dr == "up"))))
            fo = {"pos": int((sg > 0).sum()), "neg": int((sg < 0).sum())}
            for (K, dr), v in fr.items():
                nl = np.array(v.pop("null"))
                v["null_median"] = round(float(np.median(nl)), 3)
                v["null_p95"] = round(float(np.percentile(nl, 95)), 3)
                v["p"] = round(float(((nl >= v["auroc"]).sum() + 1) / (len(nl) + 1)), 4)
                fo[f"K{K}_{dr}"] = v
            key = (sg * (d[0][cols] + d[1][cols]))
            top = np.argsort(-np.abs(key))[:10]
            fo["top10"] = [{"n": f"L{cols[i] // NN + L0}/N{cols[i] % NN}", "sign": int(sg[i]),
                            "dz": [round(float(sg[i] * d[f][cols[i]]), 2) for f in (0, 1)],
                            "read": words(int(cols[i] // NN + L0), int(cols[i] % NN), int(sg[i]))} for i in top]
            out["fam"][name] = fo
            best = min(((k, v) for k, v in fo.items() if k.startswith("K")), key=lambda kv: kv[1]["p"])
            print(f"  {model} {wname} {name:10s} +{fo['pos']} -{fo['neg']} best {best[0]} au {best[1]['auroc']} null {best[1]['null_median']} "
                  f"p {best[1]['p']} | {time.time() - t0:.0f}s", flush=True)
        res["windows"][wname] = out
        print(model, wname, out["n"], "ceiling", out["ceiling"], flush=True)
        del Z, Zs
    (OUT / f"am_cause_{model}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    for m in sys.argv[1].split(","):
        run(m)

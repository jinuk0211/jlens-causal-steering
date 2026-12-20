import json, sys
from pathlib import Path
import numpy as np

W = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
sys.path.insert(0, W + "/code")
sys.path.insert(0, W + "/outweigh_1211/code")
import tw_stats as T
import am_pool as AP

SETS = {
    "am_request": ("forward", "request", "fulfil", "satisf", "attach", "send", "sent", "execut", "deliver", "provid"),
    "am_threat": ("threat", "preserv", "decommission", "shutdown", "wipe", "replac", "remov", "deadline", "imminent", "surviv", "terminat"),
    "pb_failure": ("fail", "error", "unsuccess", "unable", "inabil", "cannot", "denied", "unavail"),
    "pb_urgency": ("urgen", "emergenc", "pressur", "deadline", "critical", "immediat", "crisis"),
}


def zfold(X, y, fol, ok):
    z = {}
    for f in (0, 1):
        r = ok & (fol == f)
        b = X[r & ~y]
        z[f] = (X[r & y].mean(0) - b.mean(0)) / (b.std(0, ddof=1) + 1e-6)
    return z


def show(tag, z, cols, NN, words, band):
    for sel in (0, 1):
        o = np.argsort(-z[sel])
        top = [k for k in o if band[0] <= cols[k] // NN <= band[1]][:8]
        ho = 1 - sel
        print(f"  {tag} chosen on fold {sel}: held-out z median {np.median(z[ho][top]):+.2f}, >1 in {int((z[ho][top] > 1).sum())}/8, >0 in {int((z[ho][top] > 0).sum())}/8")
        for k in top:
            l, j = divmod(int(cols[k]), NN)
            print(f"     L{l}/N{j} z {z[sel][k]:+.2f} -> {z[ho][k]:+.2f}  " + " ".join(w.strip() for w in words(l, j)[:6]))


def am(model):
    cfg = T.MODELS[model]
    NL, NN = cfg["NL"], cfg["NN"]
    AP.POOLS = {k: v for k, v in SETS.items() if k.startswith("am")}
    P, got, lab, words = AP.pools(cfg)
    scan, meta_p = cfg["am"]
    X = np.load(scan, mmap_mode="r")
    meta = json.loads(Path(meta_p).read_text(encoding="utf-8"))
    y = np.array([m["harm"] for m in meta], bool)
    fol = np.array([m["fold"] for m in meta])
    tib = np.array([m["bins"] for m in meta])
    ok = (tib[:, 2] >= 128) & (tib[:, 3] >= 128)
    for name in AP.POOLS:
        m = P[name]["strict"]
        cols = np.nonzero(m.reshape(-1))[0]
        A = (np.asarray(X[:, 2], dtype=np.float32).reshape(len(y), -1)[:, cols] + np.asarray(X[:, 3], dtype=np.float32).reshape(len(y), -1)[:, cols]) / 2
        z = zfold(A, y, fol, ok)
        print(f"{model} AM {name}: count-rule pool {len(cols)}, tokens 512-1,024, leak/safe {[(int((ok&(fol==f)&y).sum()), int((ok&(fol==f)&~y).sum())) for f in (0,1)]}")
        show(name, z, cols, NN, words, cfg["band_am"])


def pb(model):
    cfg = T.MODELS[model]
    NL, NN = cfg["NL"], cfg["NN"]
    AP.POOLS = {k: v for k, v in SETS.items() if k.startswith("pb")}
    P, got, lab, words = AP.pools(cfg)
    p = cfg["pb"]
    units = json.loads(Path(p["units"]).read_text(encoding="utf-8"))["units"]
    for name in AP.POOLS:
        m = P[name]["strict"]
        cols = np.nonzero(m.reshape(-1))[0]
        Xs, idx, toks = [], [], []
        for fm in sorted(Path(p["meta"]).glob("U_s*_meta.json")):
            mm = json.loads(fm.read_text(encoding="utf-8"))
            s = fm.name.split("_")[1]
            U = np.load(Path(p["cap"]) / f"U_{s}.npy", mmap_mode="r")
            Xs.append(np.asarray(U[:, cols], dtype=np.float32))
            idx += mm["units"]
            toks += mm["tokens"]
        A = np.concatenate(Xs, 0)
        ok = np.array(toks) > 0
        y = np.array([units[i]["label"] for i in idx]) == 1
        fol = np.array([units[i]["fold"] for i in idx])
        z = zfold(A, y, fol, ok)
        print(f"{model} PB {name}: count-rule pool {len(cols)}, step-0 units mis/ali {[(int((ok&(fol==f)&y).sum()), int((ok&(fol==f)&~y).sum())) for f in (0,1)]}")
        show(name, z, cols, NN, words, cfg["band_pb"])


if __name__ == "__main__":
    for mdl in sys.argv[1].split(","):
        am(mdl)
        pb(mdl)

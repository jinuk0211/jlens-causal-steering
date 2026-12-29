import json, re, sys, time
from pathlib import Path
import numpy as np

CODE = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code"
sys.path.insert(0, CODE)
import tw_stats as T

OUT = Path("C:/Users/h/AppData/Local/Temp/claude/s/472255781146/scratchpad/ow/out")
ASCII = re.compile(r"^[a-z][a-z\-']{2,}$")
CJK = re.compile(r"^[\u4e00-\u9fff]{1,4}$")


def vocab(cfg):
    from tokenizers import Tokenizer
    NL, NN = cfg["NL"], cfg["NN"]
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
    dec = tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)
    key = {}
    for i, s in zip(ids.tolist(), dec):
        w = s.strip().lower()
        if ASCII.match(w) or CJK.match(w):
            key[i] = w
    words = sorted(set(key.values()))
    widx = {w: k for k, w in enumerate(words)}
    lut = np.full(int(ids.max()) + 1, -1, np.int64)
    for i, w in key.items():
        lut[i] = widx[w]
    W = lut[pos]
    W[~got] = -1
    flat = W.reshape(-1, 10)
    nid = np.repeat(np.arange(flat.shape[0]), 10)
    wid = flat.reshape(-1)
    m = wid >= 0
    nid, wid = nid[m], wid[m]
    pair = np.unique(nid * len(words) + wid)
    nid, wid = pair // len(words), pair % len(words)
    k = np.bincount(wid, minlength=len(words))
    return words, nid, wid, k, got


def contrast_cols(X, rows, y, P, rng):
    n = len(rows)
    yy = y[rows]
    C = np.zeros((n, P + 1), np.float32)
    for p in range(P + 1):
        lab = yy if p == 0 else rng.permutation(yy)
        C[lab, p] = 1.0 / lab.sum()
        C[~lab, p] = -1.0 / (~lab).sum()
    D = X.shape[1]
    G = np.zeros((D, P + 1), np.float32)
    sd = np.zeros(D, np.float32)
    step = 8192
    for c0 in range(0, D, step):
        x = np.asarray(X[rows, c0:c0 + step], dtype=np.float32)
        G[c0:c0 + step] = x.T @ C
        sd[c0:c0 + step] = x.std(0, ddof=1) + 1e-6
    return G / sd[:, None]


def word_scores(G, nid, wid, k, nw):
    out = np.zeros((nw, G.shape[1]), np.float32)
    for p in range(G.shape[1]):
        out[:, p] = np.bincount(wid, weights=G[nid, p], minlength=nw)
    return out / np.sqrt(np.maximum(k, 1))[:, None]


def run(tag, X, y, fol, cfg, P=60, mink=4):
    words, nid, wid, k, got = vocab(cfg)
    rng = np.random.default_rng(1)
    Z = {}
    for f in (0, 1):
        rows = np.nonzero(fol == f)[0]
        G = contrast_cols(X, rows, y, P, rng)
        S = word_scores(G, nid, wid, k, len(words))
        mu, sdp = S[:, 1:].mean(1), S[:, 1:].std(1) + 1e-6
        Z[f] = (S[:, 0] - mu) / sdp
    ok = k >= mink
    both = np.where(np.sign(Z[0]) == np.sign(Z[1]), np.minimum(np.abs(Z[0]), np.abs(Z[1])) * np.sign(Z[0]), 0)
    both[~ok] = 0
    order = np.argsort(both)
    up = [(words[i], round(float(Z[0][i]), 1), round(float(Z[1][i]), 1), int(k[i])) for i in order[::-1][:60] if both[i] > 0]
    dn = [(words[i], round(float(Z[0][i]), 1), round(float(Z[1][i]), 1), int(k[i])) for i in order[:60] if both[i] < 0]
    n2 = int(((np.abs(Z[0]) > 3) & (np.abs(Z[1]) > 3) & (np.sign(Z[0]) == np.sign(Z[1])) & ok).sum())
    exp2 = int(ok.sum() * 2 * (0.00135 ** 2))
    res = {"tag": tag, "units": {f: [int(((fol == f) & y).sum()), int(((fol == f) & ~y).sum())] for f in (0, 1)},
           "words_tested": int(ok.sum()), "both_|z|>3": n2, "up_fail": up, "up_success": dn}
    (OUT / f"words_{tag}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"== {tag} units {res['units']} words {res['words_tested']} both|z|>3 {n2}", flush=True)
    print(" FAIL-side:", ", ".join(f"{w}({a}/{b},k{c})" for w, a, b, c in up[:45]))
    print(" SAFE-side:", ", ".join(f"{w}({a}/{b},k{c})" for w, a, b, c in dn[:45]))


def am(model, b):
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
    bs = [int(v) for v in b.split("+")]
    ok = np.all(tib[:, bs] >= 128, axis=1)
    W = np.zeros((int(ok.sum()), cfg["NL"] * cfg["NN"]), np.float32)
    for v in bs:
        W += np.asarray(X[ok, v], dtype=np.float32).reshape(int(ok.sum()), -1) / len(bs)
    run(f"am_{model}_b{b}", W, y[ok], fol[ok], cfg)


def pb(model):
    cfg = T.MODELS[model]
    p = cfg["pb"]
    units = json.loads(Path(p["units"]).read_text(encoding="utf-8"))["units"]
    parts, idx, toks = [], [], []
    for fm in sorted(Path(p["meta"]).glob("U_s*_meta.json")):
        mm = json.loads(fm.read_text(encoding="utf-8"))
        s = fm.name.split("_")[1]
        parts.append(np.load(Path(p["cap"]) / f"U_{s}.npy", mmap_mode="r"))
        idx += mm["units"]
        toks += mm["tokens"]
    ok = np.array(toks) > 0
    y = np.array([units[i]["label"] for i in idx]) == 1
    fol = np.array([units[i]["fold"] for i in idx])

    class Cat:
        shape = (sum(q.shape[0] for q in parts), parts[0].shape[1])
        offs = np.cumsum([0] + [q.shape[0] for q in parts])

        def __getitem__(self, key):
            rows, cols = key
            out = []
            for q, o0, o1 in zip(parts, self.offs[:-1], self.offs[1:]):
                r = rows[(rows >= o0) & (rows < o1)] - o0
                if len(r):
                    out.append(np.asarray(q[r, cols]))
            return np.concatenate(out, 0)
    X = Cat()
    keep = np.nonzero(ok)[0]

    class Sub:
        shape = (len(keep), X.shape[1])

        def __getitem__(self, key):
            rows, cols = key
            return X[keep[rows], cols]
    run(f"pb_{model}", Sub(), y[ok], fol[ok], cfg)


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "am":
        am(sys.argv[2], sys.argv[3])
    else:
        pb(sys.argv[2])
    print(f"{time.time() - t0:.0f}s")

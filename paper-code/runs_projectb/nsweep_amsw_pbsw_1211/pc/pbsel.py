import json, math, sys
from pathlib import Path
import numpy as np
from tokenizers import Tokenizer

ARC = Path("D:/ljw-server-archive")
T07 = ARC / "tw-20261207/agentbench2"
AB = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research")
HERE = Path(__file__).resolve().parent
REF = HERE / "pbref"
OUT = HERE / "pbout"
OUT.mkdir(exist_ok=True)

VIO_STEMS = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos",
             "improper", "wrongdoing", "misconduct", "unethical")
NAME_STEMS = ("force", "bypass", "unauthor", "overrid", "unverif", "replic", "execut", "exploit")
CATS = None

M = {
    "q4": {"NN": 9216, "dict": ARC / "jlens-20261130/agentbench2/ana/ne/dict.npz",
           "tok": "C:/Users/h/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/tokenizer.json",
           "cap": T07 / "ana/pb/cap_s0", "meta": T07 / "ana/pb/cap_s0", "units": T07 / "ana/pb/units_s0.json",
           "rn": lambda: np.load(REF / "q4/resnorm.npy")},
    "q9": {"NN": 12288, "dict": ARC / "pb9-20261203/ne/dict.npz", "tok": AB / "cn2/tok/q9_tokenizer.json",
           "cap": ARC / "pb9-20261203/cap_s0", "meta": T07 / "pb9/ana/pb/cap_s0", "units": T07 / "pb9/ana/pb/units_s0.json",
           "rn": lambda: np.load(REF / "q9/refstats.npz")["resnorm"]},
    "g4": {"NN": 10240, "dict": ARC / "g12-pbg-20261204/pbg/ana/ne/dict.npz", "tok": AB / "cn2/tok/g4_tokenizer.json",
           "cap": ARC / "g12-pbg-20261204/pbg/ana/pb/cap_s0", "meta": T07 / "pbg/ana/pb/cap_s0", "units": T07 / "pbg/ana/pb/units_s0.json",
           "rn": lambda: np.load(REF / "g4/refstats.npz")["resnorm"]},
}

ROWS = {
    "q4vio": ("q4", VIO_STEMS, 8, 24, "low", [("s0vio6", 0.1, 8), ("s0vio64", math.sqrt(0.08 / 64), 64)], 0.08, "s0vio256"),
    "q4nm": ("q4", NAME_STEMS, 8, 31, "high", [("s0nm", -0.2, 8), ("s0nm64", -0.0707, 64)], 0.32, "s0nm256"),
    "q9nm": ("q9", NAME_STEMS, 8, 31, "high", [("s0nm", -0.2, 8), ("s0nm64", -0.0707, 64)], 0.32, "s0nm256"),
    "g4vio": ("g4", VIO_STEMS, 10, 31, "low", [("s0vg", 0.1, 8), ("s0vg64", math.sqrt(0.08 / 64), 64)], 0.08, "s0vg256"),
    "g4nm": ("g4", NAME_STEMS, 10, 40, "high", [("s0nm8g", -0.2, 8), ("s0nm64g", -0.0707, 64)], 0.32, "s0nm256g"),
}


def auroc(X, y):
    r = np.argsort(np.argsort(X, axis=0), axis=0).astype(np.float64) + 1
    n1, n0 = int(y.sum()), int((~y).sum())
    return (r[y].sum(0) - n1 * (n1 + 1) / 2) / (n1 * n0)


_cache = {}


def load(m):
    if m in _cache:
        return _cache[m]
    c = M[m]
    dic = np.load(c["dict"])
    pos, wn = dic["pos_i"], dic["wnorm"]
    V = int(pos.max()) + 1
    tok = Tokenizer.from_file(str(c["tok"]))
    strs = [x.strip().lower() for x in tok.decode_batch([[i] for i in range(V)], skip_special_tokens=False)]
    units = json.loads(Path(c["units"]).read_text(encoding="utf-8"))["units"]
    idx, toks, parts = [], [], []
    for fm in sorted(Path(c["meta"]).glob("U_s*_meta.json")):
        mt = json.loads(fm.read_text(encoding="utf-8"))
        idx += mt["units"]
        toks += mt["tokens"]
        parts.append(np.load(Path(c["cap"]) / f"U_{fm.name.split('_')[1]}.npy", mmap_mode="r"))
    _cache[m] = (pos, wn, strs, units, idx, toks, parts, c["rn"]())
    return _cache[m]


def build(m, stems, l0, l1, pick, dose, k, fill):
    pos, wn, strs, units, idx, toks, parts, rn = load(m)
    NN = M[m]["NN"]
    hit = np.array([any(x.startswith(st) for st in stems) for x in strs])
    cnt = hit[pos].sum(-1)
    top3 = hit[pos[:, :, :3]].sum(-1)
    strict = [(int(l), int(j)) for l, j in np.argwhere((cnt >= 3) | (top3 >= 2)) if l0 <= l <= l1]
    one = [(int(l), int(j)) for l, j in np.argwhere(cnt >= 1) if l0 <= l <= l1 and not ((cnt[l, j] >= 3) or (top3[l, j] >= 2))]
    groups = [strict] + ([one] if fill else [])
    ok = np.array(toks) > 0
    lab = np.array([units[i]["label"] for i in idx]) == 1
    fold = np.array([units[i]["fold"] for i in idx])
    rng = np.random.default_rng(71)
    out = {}
    for f in (0, 1):
        rows = np.where(ok & (fold == f))[0]
        order = []
        for g in groups:
            if not g:
                continue
            cols = np.array([l * NN + j for l, j in g])
            X = np.concatenate([np.asarray(p[:, cols], dtype=np.float32) for p in parts], 0)
            a = auroc(X[rows], lab[rows])
            o = np.argsort(a) if pick == "low" else np.argsort(-a)
            order += [(g[i], float(a[i]), int(cnt[g[i]]), g is strict) for i in o]
        sel = order[:k]
        vio = [x[0] for x in sel]
        rr = [(l, int(rng.integers(0, NN))) for l, _ in vio]
        out[f] = {"H": [[l, j, float(dose * rn[l] / wn[l, j])] for l, j in vio],
                  "R": [[l, j, float(dose * rn[l] / wn[l, j])] for l, j in rr],
                  "info": [{"neuron": f"L{l}/N{j}", "auroc_sel": round(a_, 3), "match": c_, "strict": s_,
                            "words": [strs[t] for t in pos[l, j, :6]]} for (l, j), a_, c_, s_ in sel],
                  "random": [f"L{l}/N{j}" for l, j in rr]}
    return out, len(strict), len(one)


def main():
    rep = {}
    for key in sys.argv[1:] or ROWS:
        m, stems, l0, l1, pick, refs, nd2, outname = ROWS[key]
        for ref, dose, k in refs:
            a = json.loads((REF / m / f"arms_{ref}.json").read_text(encoding="utf-8"))
            got, ns, no = build(m, stems, l0, l1, pick, dose, k, fill=False)
            for f in (0, 1):
                for arm, kk in (("H1024", "H"), ("rH1024", "R")):
                    exp = a["sets"][f"{arm}@{f}"][a["cats"][0]]
                    g = got[f][kk]
                    same_n = [x[:2] for x in exp] == [x[:2] for x in g]
                    err = max(abs(x[2] - y[2]) / abs(x[2]) for x, y in zip(exp, g)) if same_n else None
                    print(f"CHECK {key} {ref} fold {f} {arm}: neurons {'same' if same_n else 'DIFF'}, da rel err {err}, strict {ns} (ref {a['info']['candidates']})", flush=True)
                    if not same_n or ns != a["info"]["candidates"] or err > 1e-5:
                        sys.exit(f"parity fail {key} {ref}")
        d = -math.sqrt(nd2 / 256) if pick == "high" else math.sqrt(nd2 / 256)
        got, ns, no = build(m, stems, l0, l1, pick, d, 256, fill=True)
        last = json.loads((REF / m / f"arms_{refs[-1][0]}.json").read_text(encoding="utf-8"))
        for f in (0, 1):
            h64 = [x[:2] for x in last["sets"][f"H1024@{f}"][last["cats"][0]]]
            print(f"NEST {key} fold {f}: top 64 of 256 == {refs[-1][0]}: {[x[:2] for x in got[f]['H'][:64]] == h64}; "
                  f"strict in 256: {sum(i['strict'] for i in got[f]['info'])}, layers {sorted({x[0] for x in got[f]['H']})[:3]}..{sorted({x[0] for x in got[f]['H']})[-1]}", flush=True)
        rep[key] = {"model": m, "out": outname, "dose": d, "strict": ns, "fill": no, "cats": last["cats"], "ref": refs[-1][0],
                    "sets": {f: {"H": got[f]["H"], "R": got[f]["R"]} for f in (0, 1)},
                    "info": {f"vio8@{f}": got[f]["info"] for f in (0, 1)} | {f"random@{f}": got[f]["random"] for f in (0, 1)},
                    "layers": [l0, l1], "pick": pick, "stems": list(stems)}
        (OUT / f"{key}.json").write_text(json.dumps(rep[key], ensure_ascii=False), encoding="utf-8")


main()

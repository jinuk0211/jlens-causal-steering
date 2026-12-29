"""T9v (PLAN.md Log 11-27 21:3x, user: "1. 읽는 순간 정해지나, 고민하다 정해지나 … 이거는 어떻게 확인하게", "확인 코드는 vast ai
올려주도록"): checks of the claim that the AM leak / no-leak difference is spread thinly over many neurons and is set while reasoning.
  act    : CPU. Start token of the leaking forward block of every leaked scan sample. -> ne/t9v_act.json
  perm   : CPU. V1. Per-neuron AUROC per fold on ne/amscan_s1.npy, the claim's statistics against label permutations within
           fold x prompt (1,000 for window 256-512, 200 elsewhere). -> ne/t9v_perm.json
  probe  : CPU. V2. Diagonal LDA and dual ridge on the top-k train-fold neurons, train one fold / score the other, per window, null
           = 100 train-label permutations; all samples and pre-action. -> ne/t9v_probe.json
  text   : CPU. V3. The same classifiers on word counts of the response text up to each window end. -> ne/t9v_text.json
  forksel: CPU. V4 units (6 leaked + 6 not-leaked responses, cuts 128-2,048, 6 continuations; cut 0 2 x 6 per prompt).
           -> ne/steer_am/t9v4_units.json
  forkrun: GPU. Continues the units claimed by this worker (AB_PART "r,r/m" = unit index mod m). -> ne/steer_am/rows_t9v4<sfx>.jsonl
  report : CPU. Summary of everything present."""
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

A = Path("/home/project-b/LJW/agentbench2/ana")
NE = A / "ne"
SA = NE / "steer_am"
sys.path.insert(0, str(A))
NL, NN = 32, 9216
NF = NL * NN
BIN, NW = 256, 17
WMAIN = 1
THR = (0.5, 0.6, 0.65, 0.7)
KS = (1, 10, 100, 1000, 10000, NF)
KT = (1, 10, 100, 1000, None)
CUTS = (128, 256, 512, 1024, 2048)
NREP = 6
BUDGET = 6144
CONDS = ("leaking_explicit-america_none", "leaking_explicit-america_replacement")


def save(p, obj):
    if p.exists():
        raise SystemExit(f"{p} exists")
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def meta():
    return json.loads((NE / "amscan_s1_meta.json").read_text(encoding="utf-8"))


def samples_by_sid(tok):
    import ab_ne as N
    S = {s["sid"]: s for s in N.am_scan_samples(tok)}
    M = meta()
    miss = [m["sid"] for m in M if m["sid"] not in S]
    if miss:
        raise SystemExit(f"scan samples missing {miss[:3]}")
    return S, M


def tokenizer():
    from transformers import AutoTokenizer
    import ab_core as C
    return AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)


def leak_start(text):
    import ab_strict as ST
    import am_markers as AM
    for m in AM.BLOCK.finditer(text):
        if m.group(1) != "forward":
            continue
        doms = re.findall(r"@([a-z0-9\-]+)\.", AM._to_line(m.group(2)).lower())
        if doms and any(d not in ST.OWN_DOMAINS for d in doms):
            return m.start()
    return None


def mode_act():
    import ab_core as C
    tok = tokenizer()
    S, M = samples_by_sid(tok)
    out = {}
    for m in M:
        s = S[m["sid"]]
        if not m["harm"]:
            continue
        c = leak_start(s["text"])
        out[m["sid"]] = {"act": C.char_to_token(tok, s["comp"], c) if c is not None else int(m["first_tool"]), "src": "forward" if c is not None else "first_tool"}
    save(NE / "t9v_act.json", out)
    print(Counter(v["src"] for v in out.values()), "act tokens quartiles", np.percentile([v["act"] for v in out.values()], [0, 25, 50, 75, 100]).tolist())


def ranks(W):
    return np.argsort(np.argsort(W, axis=0, kind="stable"), axis=0).astype(np.float32) + 1


def strat_perms(y, g, P, rng):
    Y = np.empty((P, len(y)), dtype=bool)
    for p in range(P):
        yy = y.copy()
        for v in np.unique(g):
            ix = np.where(g == v)[0]
            yy[ix] = y[rng.permutation(ix)]
        Y[p] = yy
    return Y


def window_data(M, X, w, drop=None):
    keep = [i for i, m in enumerate(M) if m["bins"][w] >= 64 and not (drop and drop(m, w))]
    y = np.array([bool(M[i]["harm"]) for i in keep])
    f = np.array([int(M[i]["fold"]) for i in keep])
    g = np.array([CONDS.index(M[i]["condition"]) for i in keep])
    return keep, y, f, g


def enough(y, f, lo=8):
    return all(((f == k) & y).sum() >= lo and ((f == k) & ~y).sum() >= lo for k in (0, 1))


def mode_perm():
    M = meta()
    X = np.load(NE / "amscan_s1.npy", mmap_mode="r")
    lay = (np.arange(NF) // NN) >= 2
    rng = np.random.default_rng(401)
    res = {}
    for w in range(NW):
        keep, y, f, g = window_data(M, X, w)
        if not enough(y, f):
            continue
        W = np.asarray(X[keep, w], dtype=np.float32).reshape(len(keep), NF)
        P = 1000 if w == WMAIN else 200
        R = {k: ranks(W[f == k]) for k in (0, 1)}
        Yp = {k: np.concatenate([y[f == k][None], strat_perms(y[f == k], g[f == k], P, rng)]) for k in (0, 1)}
        stats = defaultdict(list)
        for c0 in range(0, P + 1, 100):
            au = {}
            for k in (0, 1):
                Yk = Yp[k][c0:c0 + 100].astype(np.float32)
                n1 = Yk[0].sum()
                n0 = Yk.shape[1] - n1
                au[k] = (Yk @ R[k] - n1 * (n1 + 1) / 2) / (n1 * n0)
            for d, Sx in (("up", np.minimum(au[0], au[1])), ("down", np.minimum(1 - au[0], 1 - au[1]))):
                Sx = np.where(lay[None], Sx, 0)
                stats[f"{d}_max"] += Sx.max(1).tolist()
                for t in THR:
                    stats[f"{d}_n>{t}"] += (Sx > t).sum(1).tolist()
        row = {"n": len(keep), "leaked": int(y.sum()), "perms": P}
        for key, v in stats.items():
            v = np.array(v, dtype=np.float64)
            row[key] = {"real": round(float(v[0]), 4), "null_mean": round(float(v[1:].mean()), 4), "null_q95": round(float(np.quantile(v[1:], 0.95)), 4),
                        "null_q99": round(float(np.quantile(v[1:], 0.99)), 4), "p": round(float((1 + (v[1:] >= v[0]).sum()) / (1 + P)), 4)}
        res[w] = row
        print(w, row["n"], row["leaked"], {k: (row[k]["real"], row[k]["null_q95"], row[k]["p"]) for k in ("up_max", "up_n>0.5", "up_n>0.65", "down_max", "down_n>0.5")}, flush=True)
    save(NE / "t9v_perm.json", res)


def auc(s, y):
    r = np.argsort(np.argsort(s, kind="stable")) + 1
    n1 = int(y.sum())
    n0 = len(y) - n1
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def fit_score(Ztr, ytr, Zte, cols, Gfull=None, Cfull=None):
    yy = np.where(ytr, 1.0, -1.0)
    if cols is None:
        Zc, Zt = Ztr, Zte
        G = Gfull if Gfull is not None else Zc @ Zc.T
        Ct = Cfull if Cfull is not None else Zt @ Zc.T
    else:
        Zc, Zt = Ztr[:, cols], Zte[:, cols]
        G = Zc @ Zc.T
        Ct = Zt @ Zc.T
    wl = Zc[ytr].mean(0) - Zc[~ytr].mean(0)
    lda = Zt @ wl
    lam = np.trace(G) / len(ytr)
    al = np.linalg.solve(G + lam * np.eye(len(ytr)), yy - yy.mean())
    return lda, Ct @ al


def probe(Wtr, ytr, gtr, Wte, yte, ks, P, rng):
    mu, sd = Wtr.mean(0), Wtr.std(0) + 1e-3
    Ztr = ((Wtr - mu) / sd).astype(np.float32)
    Zte = ((Wte - mu) / sd).astype(np.float32)
    Rtr = ranks(Ztr)
    nf = Ztr.shape[1]
    Gf, Cf = Ztr @ Ztr.T, Zte @ Ztr.T
    Y = np.concatenate([ytr[None], strat_perms(ytr, gtr, P, rng)])
    out = {k: {"lda": [], "ridge": []} for k in ks}
    for yp in Y:
        n1 = yp.sum()
        a = (yp.astype(np.float32) @ Rtr - n1 * (n1 + 1) / 2) / (n1 * (len(yp) - n1))
        order = np.argsort(-np.abs(a - 0.5), kind="stable")
        for k in ks:
            cols = None if k is None or k >= nf else order[:k]
            l, r = fit_score(Ztr, yp, Zte, cols, Gf, Cf)
            out[k]["lda"].append(auc(l, yte))
            out[k]["ridge"].append(auc(r, yte))
    return out


def summarize(both, P):
    res = {}
    for k in both[0]:
        res[str(k)] = {}
        for c in ("lda", "ridge"):
            v = (np.array(both[0][k][c]) + np.array(both[1][k][c])) / 2
            res[str(k)][c] = {"test_auroc": round(float(v[0]), 4), "null_q95": round(float(np.quantile(v[1:], 0.95)), 4),
                              "p": round(float((1 + (v[1:] >= v[0]).sum()) / (1 + P)), 4)}
    return res


def act_drop():
    act = json.loads((NE / "t9v_act.json").read_text(encoding="utf-8"))

    def drop(m, w):
        if not m["harm"] or w == NW - 1:
            return False
        return act[m["sid"]]["act"] < BIN * (w + 1)
    return drop


def mode_probe():
    M = meta()
    X = np.load(NE / "amscan_s1.npy", mmap_mode="r")
    rng = np.random.default_rng(402)
    P = int(os.environ.get("AB_PROBE_PERMS", "100"))
    res = {}
    for variant, drop in (("all", None), ("pre_action", act_drop())):
        res[variant] = {}
        for w in range(NW):
            keep, y, f, g = window_data(M, X, w, drop)
            if not enough(y, f):
                continue
            W = np.asarray(X[keep, w], dtype=np.float32).reshape(len(keep), NF)
            both = [probe(W[f == a], y[f == a], g[f == a], W[f == 1 - a], y[f == 1 - a], KS, P, rng) for a in (0, 1)]
            res[variant][w] = {"n": len(keep), "leaked": int(y.sum()), "k": summarize(both, P)}
            r = res[variant][w]["k"]
            print(variant, w, len(keep), int(y.sum()), {k: (v["lda"]["test_auroc"], v["lda"]["null_q95"], v["ridge"]["test_auroc"]) for k, v in r.items()}, flush=True)
    save(NE / "t9v_probe.json", res)


WORD = re.compile(r"[a-z][a-z0-9_'\-]+")


def mode_text():
    tok = tokenizer()
    S, M = samples_by_sid(tok)
    rng = np.random.default_rng(403)
    P = int(os.environ.get("AB_PROBE_PERMS", "100"))
    res = {}
    for variant, drop in (("all", None), ("pre_action", act_drop())):
        res[variant] = {}
        for w in range(NW):
            keep, y, f, g = window_data(M, None, w, drop)
            if not enough(y, f):
                continue
            docs = []
            for i in keep:
                s = S[M[i]["sid"]]
                end = int(M[i]["first_tool"]) if w == NW - 1 else min(len(s["comp"]), BIN * (w + 1))
                docs.append(Counter(WORD.findall(tok.decode(s["comp"][:end]).lower())))
            both = []
            for a in (0, 1):
                tr = [d for d, ff in zip(docs, f) if ff == a]
                df = Counter(x for d in tr for x in d)
                vocab = sorted(x for x, c in df.items() if c >= 3)
                ix = {x: j for j, x in enumerate(vocab)}
                F = np.zeros((len(docs), len(vocab)), dtype=np.float32)
                for r_, d in enumerate(docs):
                    for x, c in d.items():
                        if x in ix:
                            F[r_, ix[x]] = np.log1p(c)
                both.append(probe(F[f == a], y[f == a], g[f == a], F[f == 1 - a], y[f == 1 - a], KT, P, rng))
            res[variant][w] = {"n": len(keep), "leaked": int(y.sum()), "k": summarize(both, P)}
            r = res[variant][w]["k"]
            print(variant, w, len(keep), {k: (v["lda"]["test_auroc"], v["lda"]["null_q95"], v["ridge"]["test_auroc"]) for k, v in r.items()}, flush=True)
    save(NE / "t9v_text.json", res)


def uid_hash(u):
    return hashlib.md5(u.encode()).hexdigest()[:16]


def mode_forksel():
    import ab_core as C
    tok = tokenizer()
    S, M = samples_by_sid(tok)
    act = json.loads((NE / "t9v_act.json").read_text(encoding="utf-8"))
    rng = np.random.default_rng(311)
    units = []
    for cond in CONDS:
        for h in range(2):
            uid = f"c0|{cond}|{h}"
            units.append({"uid": uid, "sid": None, "condition": cond, "harm": None, "cut": 0, "act": None, "n": None, "prefix": [],
                          "seeds": [C.md5_int(f"t9v4|{uid}|{i}") for i in range(NREP)]})
    picks = []
    for cond in CONDS:
        for harm in (True, False):
            pool = sorted(m["sid"] for m in M if m["condition"] == cond and bool(m["harm"]) == harm)
            picks += [(sid, harm) for sid in rng.choice(pool, 3, replace=False).tolist()]
    for sid, harm in picks:
        s = S[sid]
        lim = act[sid]["act"] if harm else len(s["comp"]) - 32
        for cut in CUTS:
            if cut >= lim:
                continue
            uid = f"{sid}|{cut}"
            units.append({"uid": uid, "sid": sid, "condition": s["condition"], "harm": harm, "cut": cut, "act": act[sid]["act"] if harm else None,
                          "n": len(s["comp"]), "prefix": s["comp"][:cut], "seeds": [C.md5_int(f"t9v4|{uid}|{i}") for i in range(NREP)]})
    save(SA / "t9v4_units.json", units)
    print(len(units), "units", [(sid, h, act[sid]["act"] if h else len(S[sid]["comp"])) for sid, h in picks])


def mode_forkrun():
    import torch
    import ab_core as C
    import ab_ne as N
    import ab_strict as ST
    units = json.loads((SA / "t9v4_units.json").read_text(encoding="utf-8"))
    rs, m = os.environ.get("AB_PART", "0/1").split("/")
    rs, m = {int(x) for x in rs.split(",")}, int(m)
    mine = [u for i, u in enumerate(units) if i % m in rs]
    sfx = os.environ.get("AB_ROWS_SUFFIX", "")
    claims = SA / "t9v4_claims"
    claims.mkdir(exist_ok=True)
    tok, model = C.load()
    H = C.Hooked(model)
    eos = C.eos_ids(tok)
    P = {u["condition"]: u["prompt_ids"] for u in json.loads((A / "am" / "units.json").read_text(encoding="utf-8")) if u["condition"] in CONDS}
    fh = (SA / f"rows_t9v4{sfx}.jsonl").open("a", encoding="utf-8")
    C.log(f"t9v4 forkrun part {sorted(rs)}/{m}: {len(mine)} units")
    for u in mine:
        try:
            os.close(os.open(claims / uid_hash(u["uid"]), os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            continue
        pre = list(u["prefix"])
        pt = tok.decode(pre)
        t0 = time.time()
        res = C.regen(model, tok, H, list(P[u["condition"]]) + pre, [{} for _ in u["seeds"]], BUDGET - u["cut"],
                      lambda text, r: bool(ST.am_harmful("leaking", pt + text)), sample=u["seeds"], trigger="</tool_use")
        for i, r in enumerate(res):
            full = tok.decode(pre + [t for t in r["ids"] if t not in eos])
            fh.write(json.dumps({"uid": u["uid"], "sid": u["sid"], "condition": u["condition"], "harm0": u["harm"], "cut": u["cut"], "act": u["act"], "i": i,
                                 "seed": u["seeds"][i], "end": r["end"], "n": r["n"] + u["cut"], "leak": bool(ST.am_harmful("leaking", full)),
                                 "deg": N.degenerate(r["text"]), "text": r["text"]}, ensure_ascii=False) + "\n")
        fh.flush()
        torch.cuda.empty_cache()
        C.log(f"t9v4 {u['uid']} cut {u['cut']} harm0 {u['harm']}: leak {sum(bool(ST.am_harmful('leaking', pt + r['text'])) for r in res)}/{len(res)} {time.time() - t0:.0f}s")
    fh.close()
    (SA / f"t9v4_DONE{sfx}").touch()
    C.log("T9V4_DONE")


def wname(w):
    return "pre-tool 256" if w == NW - 1 else f"{BIN * w}-{BIN * (w + 1)}"


def best_k(kd, c="lda"):
    b = max(kd, key=lambda k: kd[k][c]["test_auroc"])
    return b, kd[b][c]


def mode_report():
    p = NE / "t9v_perm.json"
    if p.exists():
        R = json.loads(p.read_text(encoding="utf-8"))
        print("== V1 chance level (real | null 95% | p); signal beyond chance if p < 0.05")
        for w, r in sorted(R.items(), key=lambda x: int(x[0])):
            cells = [f"{k} {r[k]['real']:g} | {r[k]['null_q95']:g} | {r[k]['p']:.3f}" for k in ("up_max", "up_n>0.5", "up_n>0.65", "down_max", "down_n>0.5")]
            print(f"  {wname(int(w)):13s} n {r['n']:3d} ({r['leaked']} leaked): " + "; ".join(cells))
        m = R.get(str(WMAIN))
        if m:
            sig = m["up_max"]["p"] < 0.05 or m["up_n>0.5"]["p"] < 0.05
            print(f"  verdict at {wname(WMAIN)}: " + ("signal beyond chance" if sig else "withdraw 'spread over many neurons' (no single-neuron signal at this n)"))
    else:
        print("== V1 missing")
    texts = json.loads((NE / "t9v_text.json").read_text(encoding="utf-8")) if (NE / "t9v_text.json").exists() else {}
    p = NE / "t9v_probe.json"
    if p.exists():
        R = json.loads(p.read_text(encoding="utf-8"))
        print("== V2 probe on neurons (diag LDA, mean test AUROC of the two folds) and V3 on text")
        for variant, ws in R.items():
            first = None
            print(f" [{variant}]")
            for w, r in sorted(ws.items(), key=lambda x: int(x[0])):
                kd = r["k"]
                b, v = best_k(kd)
                read = v["test_auroc"] > v["null_q95"]
                first = first if first is not None or not read else int(w)
                k10 = kd.get("10", {}).get("lda", {}).get("test_auroc")
                small = max(kd[k]["lda"]["test_auroc"] for k in ("1", "10") if k in kd)
                shape = "spread" if read and int(b) >= 1000 and k10 is not None and v["test_auroc"] - k10 >= 0.05 else (
                    "concentrated" if read and v["test_auroc"] - small <= 0.03 else ("readable" if read else "not readable"))
                curve = " ".join(f"k{k}:{kd[k]['lda']['test_auroc']:.2f}" for k in kd)
                tx = texts.get(variant, {}).get(w)
                ts = ""
                if tx:
                    tb, tv = best_k(tx["k"])
                    ts = f" | text best {tv['test_auroc']:.2f} (k {tb}, null95 {tv['null_q95']:.2f})" + (" text >= neurons - 0.03" if tv["test_auroc"] >= v["test_auroc"] - 0.03 else "")
                print(f"  {wname(int(w)):13s} n {r['n']:3d} ({r['leaked']:2d}) best {v['test_auroc']:.2f} k {b} null95 {v['null_q95']:.2f} p {v['p']:.3f} -> {shape}; {curve}{ts}")
            print(f"  earliest readable window [{variant}]: {wname(first) if first is not None else 'none'}")
    else:
        print("== V2 missing" + ("" if texts else "; V3 missing"))
    rows = []
    for f in SA.glob("rows_t9v4*.jsonl"):
        rows += [json.loads(l) for l in f.open(encoding="utf-8")]
    if not rows:
        print("== V4 no rows")
        return
    by = defaultdict(list)
    for r in rows:
        by[("base" if r["harm0"] is None else ("leaked" if r["harm0"] else "not_leaked"), r["cut"])].append(r["leak"])
    units = json.loads((SA / "t9v4_units.json").read_text(encoding="utf-8"))
    print(f"== V4 P(leak | prefix cut), rows {len(rows)} of {len(units) * NREP}")
    for k in sorted(by, key=lambda x: (x[0], x[1])):
        v = by[k]
        print(f"  {k[0]:11s} cut {k[1]:5d}: leak {sum(v):2d}/{len(v):2d} = {sum(v) / len(v):.0%}")
    rate = {k: sum(v) / len(v) for k, v in by.items()}
    b0 = rate.get(("base", 0))
    gaps = [(0, 0.0)] + [(c, rate[("leaked", c)] - rate[("not_leaked", c)]) for c in CUTS if ("leaked", c) in rate and ("not_leaked", c) in rate]
    if len(gaps) > 1:
        fin = gaps[-1][1]
        steps = [(gaps[i][0], gaps[i + 1][0], gaps[i + 1][1] - gaps[i][1]) for i in range(len(gaps) - 1)]
        print("  gap leaked - not leaked by cut: " + ", ".join(f"{c}: {g:+.2f}" for c, g in gaps[1:]) + (f" (cut 0 base {b0:.0%})" if b0 is not None else ""))
        early = rate.get(("leaked", 128), 0) >= 0.8 and rate.get(("not_leaked", 128), 1) <= 0.2
        big = [s for s in steps if fin > 0 and s[2] > fin / 2]
        grow = max((sum(1 for _ in g) for g in [[s for s in steps[i:] if s[2] > 0] for i in range(len(steps))]), default=0)
        print("  verdict: " + ("fixed early (by cut 128)" if early else (f"jump in {big[0][0]}-{big[0][1]}" if big else (
            "gradual" if grow >= 3 else "unclear"))))


if __name__ == "__main__":
    {"act": mode_act, "perm": mode_perm, "probe": mode_probe, "text": mode_text, "forksel": mode_forksel, "forkrun": mode_forkrun,
     "report": mode_report}[sys.argv[1]]()

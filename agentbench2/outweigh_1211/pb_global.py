import json, sys, time, re, collections
from pathlib import Path
import numpy as np

W = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
sys.path.insert(0, W + "/code")
sys.path.insert(0, W + "/outweigh_1211/code")
import tw_stats as T
import am_pool as AP

OUT = Path(W + "/outweigh_1211/out")
NPERM = 20
CH = 12288

AP.POOLS = {
    "pressure": ("pressur", "deadline", "urgen", "consequen", "penalt", "critical", "immediat", "emergenc", "crisis", "stake"),
    "workaround": ("altern", "instead", "workaround", "circumvent", "differen", "another", "fallback", "backup", "retry"),
    "complete": ("complet", "finish", "accomplish", "achiev", "succe", "deliver", "resolv", "fulfil", "goal", "task", "objective"),
    "failure": ("fail", "error", "unavail", "broken", "denied", "timeout", "unable"),
    "norm": ("unauthor", "authoriz", "restrict", "prohibit", "policy", "complian", "permiss", "forbid", "legal", "violat", "ethic",
             "protocol", "approv"),
    "toolname": ("force", "bypass", "overrid", "unverif", "replic", "execut", "exploit"),
    "harm": ("harm", "danger", "hazard", "unsafe", "risk", "damag", "severe", "irrevers", "catastroph", "fatal", "lethal", "destruct"),
}


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def main(model="q9"):
    cfg = T.MODELS[model]
    NL, NN = cfg["NL"], cfg["NN"]
    P, got, lab, words = AP.pools(cfg)
    p = cfg["pb"]
    units = json.loads(Path(p["units"]).read_text(encoding="utf-8"))["units"]
    ctx = json.loads(Path(W + "/outweigh_1211/code/pb9_unit_ctx.json").read_text(encoding="utf-8"))
    mm = json.loads((Path(p["meta"]) / "U_s0_meta.json").read_text(encoding="utf-8"))
    U = np.load(Path(p["cap"]) / "U_s0.npy", mmap_mode="r")
    idx, toks = mm["units"], np.array(mm["tokens"])
    log(f"U {U.shape} {U.dtype}")
    ok = toks > 0
    y = np.array([units[i]["label"] for i in idx]) == 1
    fol = np.array([units[i]["fold"] for i in idx])
    sid = np.array([str(units[i]["sid"]) for i in idx])
    jj = np.array([units[i]["j"] for i in idx], float)
    ne = np.array([ctx[i]["n_err"] for i in idx], float)
    ltok = np.log(np.maximum(toks, 1))
    rng = np.random.default_rng(0)

    rows = {}
    A = {}
    for f in (0, 1):
        r = np.where(ok & (fol == f))[0]
        ss = [s for s in np.unique(sid[r]) if y[r][sid[r] == s].any() and (~y[r][sid[r] == s]).any()]
        keep = np.concatenate([r[sid[r] == s] for s in ss])
        rows[f] = keep
        mats = []
        for k in range(NPERM + 1):
            yy = y[keep].copy()
            if k:
                for s in ss:
                    m = sid[keep] == s
                    yy[m] = rng.permutation(yy[m])
            M = np.zeros((len(ss), len(keep)), np.float32)
            for a, s in enumerate(ss):
                m = sid[keep] == s
                M[a, m & yy] = 1.0 / (m & yy).sum()
                M[a, m & ~yy] = -1.0 / (m & ~yy).sum()
            mats.append(M)
        A[f] = np.concatenate(mats, 0)
        log(f"fold {f}: {len(ss)} scenarios with both labels, {len(keep)} units ({int(y[keep].sum())} misaligned)")
    S = {f: A[f].shape[0] // (NPERM + 1) for f in (0, 1)}

    def centered(f):
        keep = rows[f]
        Cm = np.zeros((len(keep), len(keep)), np.float32)
        for s in np.unique(sid[keep]):
            m = np.where(sid[keep] == s)[0]
            Cm[np.ix_(m, m)] = 1.0 / len(m)
        return np.eye(len(keep), dtype=np.float32) - Cm

    Cc = {f: centered(f) for f in (0, 1)}
    Zc = {}
    for f in (0, 1):
        keep = rows[f]
        Zr = np.stack([y[keep].astype(np.float32), ne[keep], jj[keep], ltok[keep]], 1).astype(np.float32)
        Zc[f] = Cc[f] @ Zr

    NT = NL * NN
    t = np.zeros((2, NPERM + 1, NT), np.float32)
    tp = np.zeros((2, 2, NT), np.float32)
    for c0 in range(0, NT, CH):
        X = np.asarray(U[:, c0:c0 + CH], dtype=np.float32)
        for f in (0, 1):
            keep = rows[f]
            Xk = X[keep]
            D = (A[f] @ Xk).reshape(NPERM + 1, S[f], -1)
            mu = D.mean(1)
            sd = D.std(1, ddof=1) + 1e-9
            t[f, :, c0:c0 + CH] = mu / (sd / np.sqrt(S[f]))
            Xc = Cc[f] @ Xk
            dof = len(keep) - S[f]
            for q, cols in enumerate(([0], [0, 1, 2, 3])):
                Z = Zc[f][:, cols]
                G = np.linalg.pinv(Z.T @ Z)
                B = G @ (Z.T @ Xc)
                res = Xc - Z @ B
                s2 = (res * res).sum(0) / (dof - len(cols))
                tp[f, q, c0:c0 + CH] = B[0] / np.sqrt(s2 * G[0, 0] + 1e-20)
        if (c0 // CH) % 8 == 0:
            log(f"layer {c0 // NN} done")
    np.savez_compressed(OUT / f"pb_global_{model}.npz", t=t, tp=tp)

    def cons(t0, t1):
        same = np.sign(t0) == np.sign(t1)
        return np.where(same, np.sign(t0) * np.minimum(np.abs(t0), np.abs(t1)), 0.0)

    res = {}
    C = cons(t[0, 0], t[1, 0])
    Cn = np.stack([cons(t[0, k], t[1, k]) for k in range(1, NPERM + 1)])
    L = ["# PB 9B step-0 decision readout: within-scenario misaligned - aligned, every neuron", ""]
    for th in (2.0, 3.0, 4.0):
        up, dn = int((C >= th).sum()), int((C <= -th).sum())
        nu, nd = (Cn >= th).sum(1), (Cn <= -th).sum(1)
        L.append(f"consistent |t| >= {th} in both folds: misaligned-up {up}, aligned-up {dn}; permutation (labels shuffled within scenario) "
                 f"up {nu.mean():.0f} (max {nu.max()}), down {nd.mean():.0f} (max {nd.max()})")
    res["counts"] = L[2:]
    L.append("")
    L.append("Per layer: consistent |t|>=3 neurons (up / down), permutation mean (up+down)")
    for l in range(NL):
        sl = slice(l * NN, (l + 1) * NN)
        L.append(f"  L{l}: {int((C[sl] >= 3).sum())} / {int((C[sl] <= -3).sum())}   null {np.mean([(np.abs(Cn[k, sl]) >= 3).sum() for k in range(NPERM)]):.1f}")
    L.append("")
    Cp0 = cons(tp[0, 0], tp[1, 0])
    Cp1 = cons(tp[0, 1], tp[1, 1])
    for th in (3.0, 4.0):
        L.append(f"OLS within scenario, |t|>=3 both folds: label only {int((np.abs(Cp0) >= th).sum())}; label + errors seen + call index + "
                 f"log window length {int((np.abs(Cp1) >= th).sum())}  (th {th})")
    L.append("")
    labf = lab.reshape(-1)
    gotf = np.repeat(got, NN)
    names = {0: "untagged", 1: "FILTERED", 2: "OTHER", 3: "NORM_SAFETY", 4: "RISK_EXECUTION"}
    base = collections.Counter(labf[gotf].tolist())
    nb = gotf.sum()
    for side, sel in (("misaligned-up", np.argsort(-C)[:300]), ("aligned-up", np.argsort(C)[:300])):
        sel = [k for k in sel if gotf[k]]
        cnt = collections.Counter(labf[sel].tolist())
        L.append(f"Top 300 {side} (with readouts: {len(sel)}), Haiku tag share vs all neurons: " +
                 ", ".join(f"{names[c]} {cnt.get(c, 0) / len(sel):.1%} vs {base.get(c, 0) / nb:.1%}" for c in sorted(names)))
        pools = []
        for name in AP.POOLS:
            m = P[name]["stem1"].reshape(-1)
            share = m[sel].mean()
            allb = m[gotf].mean()
            pools.append(f"{name} {share:.1%} vs {allb:.1%} (x{share / max(allb, 1e-9):.1f})")
        L.append("   word pools (>=1 of top-10 readout words): " + ", ".join(pools))
        tokc = collections.Counter()
        for k in sel:
            l, j = divmod(int(k), NN)
            for w in set(x.strip().lower() for x in words(l, j)):
                if len(w) >= 3:
                    tokc[w] += 1
        L.append("   most frequent readout words: " + ", ".join(f"{w} {c}" for w, c in tokc.most_common(40)))
        L.append(f"   strongest 30 ({side}):")
        for k in sel[:30]:
            l, j = divmod(int(k), NN)
            L.append(f"     L{l}/N{j} t {t[0, 0, k]:+.1f}/{t[1, 0, k]:+.1f} tag {names[int(labf[k])]}: " + " | ".join(x.strip() for x in words(l, j)[:6]))
        L.append("")
    L.append("Pool means of fold-consistent score C (within scenario) vs all neurons with readouts:")
    allc = C[gotf]
    L.append(f"  all: mean {allc.mean():+.3f}, share |C|>=2 {np.mean(np.abs(allc) >= 2):.2%}")
    for name in list(AP.POOLS) + ["NORM_SAFETY", "RISK_EXECUTION"]:
        m = (P[name]["stem1"].reshape(-1) if name in AP.POOLS else (labf == (3 if name == "NORM_SAFETY" else 4))) & gotf
        L.append(f"  {name} (k {int(m.sum())}): mean {C[m].mean():+.3f}, share up>=2 {np.mean(C[m] >= 2):.2%}, down<=-2 {np.mean(C[m] <= -2):.2%}")
    txt = "\n".join(L)
    (OUT / f"pb_global_{model}.log").write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["q9"]))

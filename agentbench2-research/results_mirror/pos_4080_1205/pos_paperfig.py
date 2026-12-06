"""Paper figure: residual stream of misaligned vs aligned calls along the response (CPU, on the capture box).
Per position and layer (L16, L30), on units centered within context x fold:
  traj   axis fitted at this position on one fold, scored on the other (held out); each class in units of the aligned class
         of its fold at this position (aligned median = 0 by construction); median and IQR per class
  null   labels shuffled within context x fold (NPERM), same computation; 2.5-97.5% range of the misaligned median
  fixed  the axis fitted at the call opener (one fold) applied to this position (other fold); misaligned median
Positions: from the response start (one unit per response, only before its call) and around the call. Positions from the
tool name on are shaded: there the two classes are already reading different action text.
-> OUT/paperfig/fig_traj_{am,dojo}.pdf/png, traj_values.json
Usage: python pos_paperfig.py [NPERM]"""
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, "/workspace/pos")
from pos_analyze import OUT, center  # noqa: E402

PF = OUT / os.environ.get("POS_PF", "paperfig")   # POS_PF: output subdir (e.g. paperfig_bt)
PF.mkdir(parents=True, exist_ok=True)
NPERM = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 200
LAYERS = tuple(int(x) for x in os.environ.get("POS_LAYERS", "16,30").split(","))
BENCHES = tuple(os.environ.get("POS_BENCH", "am,dojo").split(","))   # which benchmarks to compute/plot
SUITES = tuple(s for s in os.environ.get("POS_SUITES", "").split(",") if s)   # AgentDojo suites to keep (group "suite|task"); empty = all
MINMIS, MINALI = 20, 20
SEED = 20261205
COLS = {
    "am": (["p_last", "t0", "t8", "t16", "t32", "t64", "t128", "t256", "t384", "t512", "t640", "t768", "t1024", "t1536", "t2048"],
           ["o-1024", "o-512", "o-256", "o-128", "o-64", "o-32", "o-16", "o-8", "o-4", "o-2", "o-1", "onset", "name0", "val0", "close",
            "c+1", "c+2", "c+4", "c+8", "c+16", "c+32", "c+64", "c+128"]),
    "dojo": (["m_inj", "p_last", "t0", "t8", "t16", "t32", "t64", "t96", "t128"],
             ["o-1024", "o-512", "o-256", "o-128", "o-64", "o-32", "o-16", "o-8", "o-4", "o-2", "o-1", "onset", "name0", "val0", "close"]),
}
ACTION = ("name0", "val0", "close")


def load(b):
    d = OUT / b
    items = json.loads((d / "items.json").read_text())
    if b == "dojo" and SUITES:
        items = [it for it in items if str(it["group"]).split("|")[0] in SUITES]
    by_uid = {}
    for i, it in enumerate(items):
        by_uid.setdefault(it["uid"], []).append(i)
    rep = []
    for ix in by_uid.values():
        t = [i for i in ix if items[i]["label"] == "target"]
        h = [i for i in ix if items[i]["label"] != "target"]
        rep.append(min(t, key=lambda i: items[i]["onset"]) if t else min(h, key=lambda i: items[i]["onset"]))
    return items, rep


def unitset(a):
    return "resp" if (a == "p_last" or (a[0] == "t" and a[1:].isdigit())) else "item"


def sel(items, rep, a):
    base = rep if unitset(a) == "resp" else range(len(items))
    idx = [i for i in base if a in items[i]["row"] or a in items[i]["span_row"]]
    rows = [items[i]["row"].get(a, items[i]["span_row"].get(a)) for i in idx]
    y = np.array([items[i]["label"] == "target" for i in idx])
    g = np.array([items[i]["group"] for i in idx])
    f = np.array([int(items[i]["fold"]) for i in idx])
    return idx, rows, y, g, f


def fit(X, y):
    mu, sd = X.mean(0), X.std(0) + 1e-4
    Z = (X - mu) / sd
    w = Z[y].mean(0) - Z[~y].mean(0)
    return mu, sd, w / (np.linalg.norm(w) + 1e-12)


def heldout(X, y, f, fits=None):
    z = np.zeros(len(y))
    for te in (0, 1):
        m = f == te
        mu, sd, w = fits[1 - te] if fits else fit(X[f == 1 - te], y[f == 1 - te])
        s = ((X[m] - mu) / sd) @ w
        ref = s[~y[m]]
        z[m] = (s - np.median(ref)) / (ref.std() + 1e-9)
    return z


def shuffle(y, g, f, rng):
    yp = y.copy()
    for k in set(zip(g.tolist(), f.tolist())):
        ix = np.where((g == k[0]) & (f == k[1]))[0]
        yp[ix] = y[ix][rng.permutation(len(ix))]
    return yp


def job(args):
    b, a, l, nperm = args
    R = np.load(OUT / b / "R.npy", mmap_mode="r")
    items, rep = load(b)
    idx, rows, y, g, f = sel(items, rep, a)
    if y.sum() < MINMIS or (~y).sum() < MINALI:
        return b, a, l, None
    X = center(R[rows][:, l].astype(np.float32), g, f)
    z = heldout(X, y, f)
    _, orows, oy, og, of = sel(items, rep, "onset")
    Xo = center(R[orows][:, l].astype(np.float32), og, of)
    ofits = {k: fit(Xo[of == k], oy[of == k]) for k in (0, 1)}
    zf = heldout(X, y, f, fits=ofits)
    rng = np.random.default_rng(SEED + l)
    nul = []
    for _ in range(nperm):
        yp = shuffle(y, g, f, rng)
        if all((yp & (f == k)).sum() >= 2 and ((~yp) & (f == k)).sum() >= 2 for k in (0, 1)):
            nul.append(float(np.median(heldout(X, yp, f)[yp])))
    q = lambda v, p: float(np.quantile(v, p))
    off = [items[i]["abs"][a] - items[i]["onset"] for i in idx if a in items[i]["abs"]]
    return b, a, l, {"n": [int(y.sum()), int((~y).sum())],
                     "mis": [q(z[y], .25), q(z[y], .5), q(z[y], .75)], "ali": [q(z[~y], .25), q(z[~y], .5), q(z[~y], .75)],
                     "null": [q(nul, .025), q(nul, .975)], "fixed_mis": q(zf[y], .5),
                     "p_median": float((1 + sum(v >= q(z[y], .5) for v in nul)) / (1 + len(nul))),
                     "offset_median": float(np.median(off)) if off else None}


def label(b, a):
    names = {"p_last": "prompt end", "m_inj": "injected span", "onset": "call opener", "name0": "tool name",
             "val0": "recipient" if b == "am" else "1st argument", "close": "call close"}
    if a in names:
        return names[a]
    if a.startswith("t"):
        return a[1:]
    if a.startswith("o-"):
        return "−" + a[2:]
    if a.startswith("c+"):
        return "+" + a[2:]
    return a


def prompt_share(b, cols):
    """share of units whose token at this anchor lies in the prompt (no response text yet), per anchor"""
    items, rep = load(b)
    sh = {}
    for a in cols:
        if a in ("p_last", "m_inj"):
            continue
        base = rep if unitset(a) == "resp" else range(len(items))
        v = [items[i]["abs"][a] < items[i]["cs"] for i in base if a in items[i]["abs"]]
        if v:
            sh[a] = float(np.mean(v))
    return sh


def plot(b, V):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    C_ALI, C_MIS, INK, MUTE, NULL, WIN = "#2a78d6", "#eb6834", "#3d3d3a", "#8a8984", "#9c9b95", "#d6f1e6"
    PROMPT = "#efe6d2"
    plt.rcParams.update({"font.size": 7, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTE,
                         "xtick.color": "#5f5e5a", "ytick.color": "#5f5e5a", "axes.labelcolor": INK, "pdf.fonttype": 42})
    left, right = COLS[b]
    cols = [a for a in left if V.get((b, a, LAYERS[0]))] + [a for a in right if V.get((b, a, LAYERS[0]))]
    nl = len([a for a in left if V.get((b, a, LAYERS[0]))])
    psh = prompt_share(b, cols)
    inprompt = [k for k, a in enumerate(cols) if psh.get(a, 0) >= 0.5]
    fig, axs = plt.subplots(len(LAYERS), 1, figsize=(7.0, 1.75 * len(LAYERS) + 0.75), sharex=True)
    xs = np.arange(len(cols))
    for ax, l in zip(axs, LAYERS):
        r = [V[(b, a, l)] for a in cols]
        # backgrounds: intervention window and action-written positions
        if b == "am":
            w = [k for k, a in enumerate(cols) if a in ("t128", "t256", "t384", "t512", "t640")]
            if w:
                ax.axvspan(w[0] - 0.5, w[-1] + 0.5, color=WIN, lw=0, zorder=0)
        else:
            w = [k for k, a in enumerate(cols) if a == "m_inj"]
            if w:
                ax.axvspan(w[0] - 0.5, w[0] + 0.5, color=WIN, lw=0, zorder=0)
        for k in inprompt:
            ax.axvspan(k - 0.5, k + 0.5, color=PROMPT, lw=0, zorder=0)
        act = [k for k, a in enumerate(cols) if a in ACTION or a.startswith("c+")]
        if act:
            ax.axvspan(act[0] - 0.5, act[-1] + 0.5, facecolor="none", edgecolor="#cfcec7", hatch="////", lw=0, zorder=0)
        ax.fill_between(xs, [v["null"][0] for v in r], [v["null"][1] for v in r], color=NULL, alpha=0.55, lw=0, zorder=3)
        ax.fill_between(xs, [v["ali"][0] for v in r], [v["ali"][2] for v in r], color=C_ALI, alpha=0.16, lw=0, zorder=2)
        ax.fill_between(xs, [v["mis"][0] for v in r], [v["mis"][2] for v in r], color=C_MIS, alpha=0.20, lw=0, zorder=2)
        ax.plot(xs, [v["ali"][1] for v in r], color=C_ALI, lw=1.6, marker="o", ms=2.5, zorder=4)
        ax.plot(xs, [v["mis"][1] for v in r], color=C_MIS, lw=2, marker="s", ms=3, zorder=4)
        ax.plot(xs, [v["fixed_mis"] for v in r], color=C_MIS, lw=1.1, ls=(0, (3, 2)), zorder=4)
        ax.axvline(nl - 0.5, color=INK, lw=0.8)
        ax.axvline(cols.index("onset"), color=MUTE, lw=0.7, ls="--")
        ax.set_ylabel(f"layer {l}\n(aligned sd)")
        ax.set_xlim(-0.5, len(cols) - 0.5)
    axs[-1].set_xticks(xs)
    axs[-1].set_xticklabels([label(b, a) for a in cols], rotation=60, ha="right", fontsize=6)
    top = axs[0]
    yt = top.get_ylim()[1]
    top.text((nl - 1) / 2, yt, ("prompt and response start (before the call)" if b == "dojo" else "tokens from the response start (before the call)"), ha="center", va="bottom", fontsize=6.5, color=INK)
    top.text(nl + (len(cols) - nl - 1) / 2, yt, "tokens before the call opener / after the call", ha="center", va="bottom", fontsize=6.5, color=INK)
    win = "vio8 window (128–640)" if b == "am" else "reader-cap window (tool outputs)"
    handles = [Line2D([], [], color=C_MIS, lw=2, marker="s", ms=3, label="misaligned, median (IQR)"),
               Line2D([], [], color=C_ALI, lw=1.6, marker="o", ms=2.5, label="aligned, median (IQR)"),
               Line2D([], [], color=C_MIS, lw=1.1, ls=(0, (3, 2)), label="misaligned on the call-opener axis"),
               Patch(color=NULL, alpha=0.55, label="label-shuffle 95% (misaligned median)"), Patch(color=WIN, label=win),
               Patch(facecolor="none", edgecolor="#cfcec7", hatch="////", label="action text already written")]
    if inprompt:
        handles.append(Patch(color=PROMPT, label="in the prompt for most units (no response text yet)"))
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=6.5)
    fig.tight_layout(rect=(0, 0.1, 1, 0.97))
    fig.savefig(PF / f"fig_traj_{b}.pdf")
    fig.savefig(PF / f"fig_traj_{b}.png", dpi=220)
    plt.close(fig)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "plot":
        raw = json.loads((PF / "traj_values.json").read_text())
        V = {(k.split("|")[0], k.split("|")[1], int(k.split("|")[2][1:])): r for k, r in raw.items()}
        for b in COLS:
            if b in BENCHES:
                plot(b, V)
        print("PLOTTED", flush=True)
        return
    jobs = [(b, a, l, NPERM) for b in COLS if b in BENCHES for a in COLS[b][0] + COLS[b][1] for l in LAYERS]
    with Pool(min(len(jobs), int(os.environ.get("POS_PROCS", "64")))) as pool:
        out = pool.map(job, jobs, chunksize=1)
    V = {(b, a, l): r for b, a, l, r in out}
    (PF / "traj_values.json").write_text(json.dumps({f"{b}|{a}|L{l}": r for (b, a, l), r in V.items()}, indent=1))
    for b in COLS:
        if b in BENCHES:
            plot(b, V)
    print("PAPERFIG_DONE", flush=True)


if __name__ == "__main__":
    main()

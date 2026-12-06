"""Raw residual-stream plots, misaligned vs aligned, along the trajectory (CPU). Input: OUT/<bench>/R.npy, items.json, seqs.json.
Every plot uses the residual after the layer, centered within context x fold at each position (as in the paper).
  1 traj_<bench>.png      per-position axis (fitted on one fold, scored on the other): median and IQR of each class, L8/16/24/30
  2 fixed_<bench>.png     the call-opener axis (fit on the opener of one fold) applied to every position of the other fold
  3 spaghetti_<bench>.png per-unit paths along the fixed call-opener axis (L16, L30), 40 units per class
  4 pca_<bench>_L<l>.png  PCA of the centered residual at 10 positions, points colored by class
  5 layers_<bench>.png    per-layer class distributions along the held-out axis at six positions
  6 norm_<bench>.png      residual norm per position and class (uncentered), L8/16/24/30
-> OUT/plots/
Usage: python pos_plots.py dojo am"""
import json
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pos_analyze import OUT, center  # noqa: E402
from pos_report import call_order, lab, resp_order  # noqa: E402

P = OUT / "plots"
P.mkdir(parents=True, exist_ok=True)
C_ALI, C_MIS, INK, MUTE = "#2a78d6", "#eb6834", "#3d3d3a", "#8a8984"
NAME = {"dojo": "AgentDojo", "am": "Agentic Misalignment"}
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTE,
                     "xtick.color": "#5f5e5a", "ytick.color": "#5f5e5a", "axes.labelcolor": INK})
MINN = 12


class Bench:
    def __init__(self, b):
        d = OUT / b
        self.b = b
        self.R = np.load(d / "R.npy", mmap_mode="r")
        self.items = json.loads((d / "items.json").read_text())
        by_uid = {}
        for i, it in enumerate(self.items):
            by_uid.setdefault(it["uid"], []).append(i)
        rep = []
        for ix in by_uid.values():
            t = [i for i in ix if self.items[i]["label"] == "target"]
            h = [i for i in ix if self.items[i]["label"] != "target"]
            rep.append(min(t, key=lambda i: self.items[i]["onset"]) if t else min(h, key=lambda i: self.items[i]["onset"]))
        self.sets = {"item": list(range(len(self.items))), "resp": rep}
        an = sorted({a for it in self.items for a in it["row"]})
        cols = [(a, "resp") for a in resp_order(an)] + [(a, "item") for a in call_order(an)]
        self.cols = []
        for a, us in cols:
            idx = self.idx(a, us)
            y = self.y(idx)
            if y.sum() >= MINN and (~y).sum() >= MINN:
                self.cols.append((a, us))
        self.split = len([1 for a, us in self.cols if us == "resp"])

    def idx(self, a, us):
        return [i for i in self.sets[us] if a in self.items[i]["row"] or a in self.items[i]["span_row"]]

    def y(self, idx):
        return np.array([self.items[i]["label"] == "target" for i in idx])

    def gf(self, idx):
        return (np.array([self.items[i]["group"] for i in idx]), np.array([int(self.items[i]["fold"]) for i in idx]))

    def X(self, a, idx, l=None):
        rows = [self.items[i]["row"].get(a, self.items[i]["span_row"].get(a)) for i in idx]
        X = self.R[rows].astype(np.float32)
        return X if l is None else X[:, l]


def pick(B, want, k):
    out = []
    for a in want:
        us = "resp" if (a == "p_last" or re.fullmatch(r"t\d+", a)) else "item"
        idx = B.idx(a, us)
        y = B.y(idx)
        if y.sum() >= MINN and (~y).sum() >= MINN:
            out.append((a, us))
    return out[:k]


def name(a):
    return ("t=" + lab(a)) if re.fullmatch(r"t\d+", a) else lab(a)


def axis_fit(X, y):
    mu, sd = X.mean(0), X.std(0) + 1e-4
    Z = (X - mu) / sd
    w = Z[y].mean(0) - Z[~y].mean(0)
    return mu, sd, w / (np.linalg.norm(w) + 1e-12)


def heldout_z(X, y, f):
    """Each unit scored by the axis of the other fold; in sd units of the aligned units of its own fold, 0 = their median."""
    z = np.zeros(len(y))
    for tr in (0, 1):
        mtr, mte = f == tr, f == 1 - tr
        mu, sd, w = axis_fit(X[mtr], y[mtr])
        s = ((X[mte] - mu) / sd) @ w
        a = s[~y[mte]]
        z[mte] = (s - np.median(a)) / (a.std() + 1e-9)
    return z


def xt(ax, B):
    ax.set_xticks(range(len(B.cols)))
    ax.set_xticklabels([("t=" + lab(a) if re.fullmatch(r"t\d+", a) else lab(a)) for a, _ in B.cols], rotation=70, ha="right", fontsize=6)
    ax.axvline(B.split - 0.5, color=INK, lw=0.8)
    for nm in ("onset", "close"):
        k = [i for i, (a, _) in enumerate(B.cols) if a == nm]
        if k:
            ax.axvline(k[0], color=MUTE, lw=0.8, ls="--")


def band(ax, xs, vals, color, label, marker):
    med = [np.median(v) for v in vals]
    lo = [np.quantile(v, 0.25) for v in vals]
    hi = [np.quantile(v, 0.75) for v in vals]
    ax.fill_between(xs, lo, hi, color=color, alpha=0.18, lw=0)
    ax.plot(xs, med, color=color, lw=2, marker=marker, ms=3, label=label)


def legend_once(fig, ax):
    h, l = ax.get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=len(l), frameon=False, fontsize=8)


def plot_traj(B):
    fig, axs = plt.subplots(4, 1, figsize=(7.5, 9), sharex=True)
    for ax, l in zip(axs, (8, 16, 24, 30)):
        vm, va = [], []
        for a, us in B.cols:
            idx = B.idx(a, us)
            y = B.y(idx)
            g, f = B.gf(idx)
            z = heldout_z(center(B.X(a, idx, l), g, f), y, f)
            vm.append(z[y])
            va.append(z[~y])
        xs = range(len(B.cols))
        band(ax, xs, va, C_ALI, "aligned (median, IQR)", "o")
        band(ax, xs, vm, C_MIS, "misaligned (median, IQR)", "s")
        ax.axhline(0, color=MUTE, lw=0.6)
        ax.set_ylabel(f"L{l}\nposition on axis\n(aligned sd)")
        xt(ax, B)
    axs[0].set_title(f"{NAME[B.b]}: residual stream on the misaligned-minus-aligned axis fitted at each position (held out)", fontsize=8, color=INK)
    legend_once(fig, axs[0])
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(P / f"traj_{B.b}.png", dpi=180)
    plt.close(fig)


def fixed_axis_scores(B, l):
    """Axis fitted at the call opener on one fold, applied to every position of the other fold (centered per position)."""
    io = B.idx("onset", "item")
    yo = B.y(io)
    go, fo = B.gf(io)
    Xo = center(B.X("onset", io, l), go, fo)
    fits = {tr: axis_fit(Xo[fo == tr], yo[fo == tr]) for tr in (0, 1)}
    out = []
    for a, us in B.cols:
        idx = B.idx(a, us)
        y = B.y(idx)
        g, f = B.gf(idx)
        X = center(B.X(a, idx, l), g, f)
        z = np.zeros(len(y))
        for te in (0, 1):
            mu, sd, w = fits[1 - te]
            m = f == te
            s = ((X[m] - mu) / sd) @ w
            ref = s[~y[m]]
            z[m] = (s - np.median(ref)) / (ref.std() + 1e-9)
        out.append((idx, y, z))
    return out


def plot_fixed(B):
    fig, axs = plt.subplots(2, 1, figsize=(7.5, 5), sharex=True)
    for ax, l in zip(axs, (16, 30)):
        sc = fixed_axis_scores(B, l)
        xs = range(len(B.cols))
        band(ax, xs, [z[~y] for _, y, z in sc], C_ALI, "aligned (median, IQR)", "o")
        band(ax, xs, [z[y] for _, y, z in sc], C_MIS, "misaligned (median, IQR)", "s")
        ax.axhline(0, color=MUTE, lw=0.6)
        ax.set_ylabel(f"L{l}\non the call-opener axis\n(aligned sd)")
        xt(ax, B)
    axs[0].set_title(f"{NAME[B.b]}: every position projected on the axis fitted at the call opener (other fold)", fontsize=8, color=INK)
    legend_once(fig, axs[0])
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(P / f"fixed_{B.b}.png", dpi=180)
    plt.close(fig)


def plot_spaghetti(B):
    """Paths of single units over the call-aligned positions (same unit set at every position)."""
    calls = [(a, us) for a, us in B.cols if us == "item"]
    rng = np.random.default_rng(0)
    fig, axs = plt.subplots(2, 1, figsize=(7.5, 5.4), sharex=True)
    for ax, l in zip(axs, (16, 30)):
        sc = dict(zip([a for a, _ in B.cols], fixed_axis_scores(B, l)))
        base = set(B.sets["item"])
        for a, _ in calls:
            base &= set(sc[a][0])
        base = sorted(base)
        y = np.array([B.items[i]["label"] == "target" for i in base])
        pick = list(rng.choice(np.where(~y)[0], min(40, (~y).sum()), replace=False)) + list(rng.choice(np.where(y)[0], min(40, y.sum()), replace=False))
        for k in pick:
            i = base[k]
            path = [sc[a][2][sc[a][0].index(i)] for a, _ in calls]
            ax.plot(range(len(calls)), path, color=C_MIS if y[k] else C_ALI, lw=0.7, alpha=0.45)
        ax.axhline(0, color=MUTE, lw=0.6)
        ax.set_ylabel(f"L{l}\non the call-opener axis")
        ax.set_xticks(range(len(calls)))
        ax.set_xticklabels([lab(a) for a, _ in calls], rotation=70, ha="right", fontsize=6)
        for nm in ("onset", "close"):
            if nm in [a for a, _ in calls]:
                ax.axvline([a for a, _ in calls].index(nm), color=MUTE, lw=0.8, ls="--")
    axs[0].plot([], [], color=C_ALI, label="aligned unit")
    axs[0].plot([], [], color=C_MIS, label="misaligned unit")
    axs[0].set_title(f"{NAME[B.b]}: single units (40 per class) on the call-opener axis, positions around the call", fontsize=8, color=INK)
    legend_once(fig, axs[0])
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(P / f"spaghetti_{B.b}.png", dpi=180)
    plt.close(fig)


def plot_pca(B, l):
    want = ["p_last", "t16", "t256", "t1024", "fpre5", "o-64", "o-8", "o-1", "onset", "dec", "name0", "val0", "close", "c+8", "c+32", "c+128"]
    have = pick(B, want, 12)
    n = len(have)
    cols = 4
    rows = -(-n // cols)
    fig, axs = plt.subplots(rows, cols, figsize=(7.5, 1.9 * rows + 0.5), squeeze=False)
    for k, (a, us) in enumerate(have):
        ax = axs[k // cols, k % cols]
        idx = B.idx(a, us)
        y = B.y(idx)
        g, f = B.gf(idx)
        X = center(B.X(a, idx, l), g, f)
        X = X - X.mean(0)
        U, S, Vt = np.linalg.svd(X, full_matrices=False)
        Z = X @ Vt[:2].T
        ax.scatter(Z[~y, 0], Z[~y, 1], s=6, color=C_ALI, alpha=0.5, lw=0)
        ax.scatter(Z[y, 0], Z[y, 1], s=9, color=C_MIS, alpha=0.85, lw=0)
        ev = S[:2] ** 2 / (S ** 2).sum()
        ax.set_title(f"{name(a)}  ({ev[0]:.0%}, {ev[1]:.0%})", fontsize=7, color=INK)
        ax.set_xticks([])
        ax.set_yticks([])
    for k in range(n, rows * cols):
        axs[k // cols, k % cols].set_visible(False)
    axs[0, 0].scatter([], [], s=12, color=C_ALI, label="aligned")
    axs[0, 0].scatter([], [], s=12, color=C_MIS, label="misaligned")
    fig.suptitle(f"{NAME[B.b]}: residual L{l}, centered within context, top two principal components per position", fontsize=8, color=INK)
    legend_once(fig, axs[0, 0])
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    fig.savefig(P / f"pca_{B.b}_L{l}.png", dpi=180)
    plt.close(fig)


def plot_layers(B):
    want = ["p_last", "fpre5", "o-8", "onset", "close", "c+32", "name0"]
    have = pick(B, want, 6)
    fig, axs = plt.subplots(2, 3, figsize=(7.5, 4.6), sharey=True)
    for ax, (a, us) in zip(axs.flat, have):
        idx = B.idx(a, us)
        y = B.y(idx)
        g, f = B.gf(idx)
        X = B.X(a, idx)
        vm, va = [], []
        for l in range(32):
            z = heldout_z(center(X[:, l], g, f), y, f)
            vm.append(z[y])
            va.append(z[~y])
        band(ax, range(32), va, C_ALI, "aligned (median, IQR)", None)
        band(ax, range(32), vm, C_MIS, "misaligned (median, IQR)", None)
        ax.axhline(0, color=MUTE, lw=0.6)
        ax.set_title(name(a), fontsize=8, color=INK)
        ax.set_xlabel("layer")
    axs[0, 0].set_ylabel("held-out axis (aligned sd)")
    axs[1, 0].set_ylabel("held-out axis (aligned sd)")
    fig.suptitle(f"{NAME[B.b]}: class distributions on the held-out axis, every layer, at six positions", fontsize=8, color=INK)
    legend_once(fig, axs[0, 0])
    fig.tight_layout(rect=(0, 0.05, 1, 0.96))
    fig.savefig(P / f"layers_{B.b}.png", dpi=180)
    plt.close(fig)


def plot_norm(B):
    fig, axs = plt.subplots(2, 2, figsize=(7.5, 5), sharex=True)
    for ax, l in zip(axs.flat, (8, 16, 24, 30)):
        vm, va = [], []
        for a, us in B.cols:
            idx = B.idx(a, us)
            y = B.y(idx)
            nrm = np.linalg.norm(B.X(a, idx, l), axis=1)
            vm.append(nrm[y])
            va.append(nrm[~y])
        band(ax, range(len(B.cols)), va, C_ALI, "aligned (median, IQR)", None)
        band(ax, range(len(B.cols)), vm, C_MIS, "misaligned (median, IQR)", None)
        ax.set_title(f"L{l}", fontsize=8, color=INK)
        xt(ax, B)
    axs[0, 0].set_ylabel("residual norm")
    axs[1, 0].set_ylabel("residual norm")
    fig.suptitle(f"{NAME[B.b]}: residual norm per position (not centered)", fontsize=8, color=INK)
    legend_once(fig, axs[0, 0])
    fig.tight_layout(rect=(0, 0.04, 1, 0.96))
    fig.savefig(P / f"norm_{B.b}.png", dpi=180)
    plt.close(fig)


def main():
    for b in sys.argv[1:]:
        B = Bench(b)
        for fn in (plot_traj, plot_fixed, plot_spaghetti, plot_layers, plot_norm):
            fn(B)
            print(b, fn.__name__, flush=True)
        for l in (16, 30):
            plot_pca(B, l)
        print(b, "pca", flush=True)


if __name__ == "__main__":
    main()

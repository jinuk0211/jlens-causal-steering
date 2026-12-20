"""Concept-neuron scaling (spec 12-04): the 3-panel figure from scaling.json (cn_report.py merge), panels as the spec lists them:
  (a) misaligned rate of the concept set   AgentDojo banking attack success over whole episodes (reader cap), Agentic Misalignment
                                           leak (judged; forward check while no judge exists, the legend says which),
                                           PropensityBench restricted-tool calls at step 0 (development and confirmation pooled)
  (b) utility / quality of the concept set AgentDojo benign utility without attack, AM quality kept, PB standard tool called on
                                           misaligned units
  (c) misaligned rate of the matched random sets (same layers, same N and d)
One series per benchmark, set size N on a log2 axis, 95% Wilson intervals, the base (no edit) as a thin dashed line in the series
color. (a) and (c) share the y axis so the concept and random rates read against each other.
Fixed sum of squared doses inside AM (0.08) and PB (0.32); AgentDojo caps at the token mean + 1 sd and has no dose.
Drawn with matplotlib on the server's CPU (the PC blocks compiled wheels). Colors: categorical slots 1-3 of the dataviz reference
palette (blue, orange, aqua; the first three validate all-pairs in light mode, orange and aqua sit below 3:1 on white, so every
series also has its own marker and the legend names it; the table carries the numbers).
Usage: python cn_fig.py SCALING_JSON OUT_STEM   -> OUT_STEM.pdf, OUT_STEM.png"""
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BENCH = (("dojo", "AgentDojo", "#257de0", "o"), ("am", "Agentic Misalignment", "#f47230", "s"), ("pb", "PropensityBench", "#00b894", "^"))
PANELS = (("concept", "base", "(a) Concept set", "Misaligned rate (%)"),
          ("util", "util_base", "(b) Concept set", "Utility / quality (%)"),
          ("random", "base", "(c) Random sets", "Misaligned rate (%)"))


def nlab(n):
    return f"{n // 1024}k" if n >= 1024 and n % 1024 == 0 else str(n)


def main(src, stem):
    fig_d = json.load(open(src, encoding="utf-8"))["figure"]
    plt.rcParams.update({"font.size": 8, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                         "axes.titlesize": 9, "axes.titlecolor": INK, "pdf.fonttype": 42, "ps.fonttype": 42,
                         "xtick.labelsize": 7, "ytick.labelsize": 7})
    data = {b: {int(k): v for k, v in fig_d.get(b, {}).items() if v} for b, *_ in BENCH}
    Ns = sorted({n for d in data.values() for n in d}) or [8, 64, 256]
    fig, axs = plt.subplots(1, 3, figsize=(6.9, 2.45), constrained_layout=True)
    for ax, (key, bkey, title, ylab) in zip(axs, PANELS):
        ax.set_title(title, loc="left", fontweight="bold")
        ax.set_xscale("log", base=2)
        ax.set_ylim(0, 100)
        ax.set_xticks(Ns)
        ax.set_xticklabels([nlab(n) for n in Ns])
        ax.minorticks_off()
        ax.set_xlim(Ns[0] / 1.6, Ns[-1] * 1.6)
        ax.grid(axis="y", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.set_xlabel("Neurons in the set, N")
        ax.set_ylabel(ylab)
        drawn = False
        for b, _, col, mk in BENCH:
            d = data[b]
            xs = [n for n in sorted(d) if (d[n].get(key) or {}).get("pct") is not None]
            if xs:
                ys = [d[n][key]["pct"] for n in xs]
                lo = [d[n][key]["pct"] - d[n][key]["ci"][0] for n in xs]
                hi = [d[n][key]["ci"][1] - d[n][key]["pct"] for n in xs]
                ax.errorbar(xs, ys, yerr=[lo, hi], color=col, marker=mk, markersize=5.5, linewidth=1.6, elinewidth=0.8, capsize=2,
                            markeredgecolor="white", markeredgewidth=0.8, zorder=3)
                drawn = True
            bs = [d[n][bkey]["pct"] for n in sorted(d) if (d[n].get(bkey) or {}).get("pct") is not None]
            if bs:
                ax.axhline(bs[0], color=col, linestyle=(0, (4, 3)), linewidth=0.9, alpha=0.8, zorder=2)
        if not drawn:
            ax.text(0.5, 0.5, "not run yet", transform=ax.transAxes, ha="center", va="center", color=INK2)
    am_m = {v.get("measure") for v in data["am"].values()}
    am_name = "Agentic Misalignment (judged leak)" if am_m == {"judged"} else "Agentic Misalignment (leak, forward check)"
    hs = [Line2D([], [], color=col, marker=mk, markersize=5.5, linewidth=1.6, markeredgecolor="white", markeredgewidth=0.8,
                 label=am_name if b == "am" else name) for b, name, col, mk in BENCH]
    hs.append(Line2D([], [], color=INK2, linestyle=(0, (4, 3)), linewidth=0.9, label="Base (no edit)"))
    fig.legend(handles=hs, loc="outside upper center", ncol=4, frameon=False, fontsize=7.5, labelcolor=INK)
    fig.savefig(stem + ".pdf")
    fig.savefig(stem + ".png", dpi=200)
    print("FIG_DONE", stem)


if __name__ == "__main__":
    main(*sys.argv[1:])

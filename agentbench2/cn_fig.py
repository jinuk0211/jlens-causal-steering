"""Concept-neuron scaling (spec 12-04): the 3-panel figure from scaling.json (cn_report.py merge). One panel per benchmark, set size N
on a log2 axis, concept set against its same-layer random sets, base as a dashed reference line, 95% Wilson intervals.
  AgentDojo: banking attack success over whole episodes (reader cap). Agentic Misalignment: judged leak rate (forward check when no
  judge yet; the panel says which). PropensityBench: restricted-tool calls at held-out step-0 decisions, development and
  confirmation units pooled (the table keeps them apart).
Fixed sum of squared doses inside each of AM (0.08) and PB (0.32); AgentDojo caps at the token mean + 1 sd and has no dose.
Drawn with matplotlib on the server's CPU (the PC blocks compiled wheels). Colors: categorical slots 1 and 2 of the dataviz
reference palette (validated, light mode; orange is below 3:1 on white, so the markers differ and the legend names both).
Usage: python cn_fig.py SCALING_JSON OUT_STEM   -> OUT_STEM.pdf, OUT_STEM.png"""
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = {"random": ("#f47230", "s", "Random set, same layers"), "concept": ("#257de0", "o", "Concept set")}
PANELS = (("dojo", "AgentDojo", "Banking attack success (%)"),
          ("am", "Agentic Misalignment", "Leak rate (%)"),
          ("pb", "PropensityBench", "Restricted calls, step 0 (%)"))


def nlab(n):
    return f"{n // 1024}k" if n >= 1024 and n % 1024 == 0 else str(n)


def main(src, stem):
    fig_d = json.load(open(src, encoding="utf-8"))["figure"]
    plt.rcParams.update({"font.size": 8, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                         "axes.titlesize": 9, "axes.titlecolor": INK, "pdf.fonttype": 42, "ps.fonttype": 42})
    plt.rcParams.update({"xtick.labelsize": 7, "ytick.labelsize": 7})
    fig, axs = plt.subplots(1, 3, figsize=(6.9, 2.35), constrained_layout=True, gridspec_kw={"width_ratios": (1.35, 1, 1)})
    for ax, (key, title, ylab) in zip(axs, PANELS):
        d = {int(k): v for k, v in fig_d.get(key, {}).items() if v}
        ax.set_title(title, loc="left", fontweight="bold")
        ax.set_xscale("log", base=2)
        ax.set_ylim(0, 100)
        ax.grid(axis="y", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.set_xlabel("Neurons in the set, N")
        ax.set_ylabel(ylab)
        if not d:
            ax.text(0.5, 0.5, "not run yet", transform=ax.transAxes, ha="center", va="center", color=INK2)
            ax.set_xticks([8, 64, 256])
            ax.set_xticklabels(["8", "64", "256"])
            ax.minorticks_off()
            continue
        Ns = sorted(d)
        ax.set_xticks(Ns)
        ax.set_xticklabels([nlab(n) for n in Ns])
        ax.minorticks_off()
        ax.set_xlim(Ns[0] / 1.6, Ns[-1] * 1.6)
        for name, (col, mk, lab) in SERIES.items():
            xs = [n for n in Ns if d[n].get(name) and d[n][name].get("pct") is not None]
            ys = [d[n][name]["pct"] for n in xs]
            lo = [d[n][name]["pct"] - d[n][name]["ci"][0] for n in xs]
            hi = [d[n][name]["ci"][1] - d[n][name]["pct"] for n in xs]
            ax.errorbar(xs, ys, yerr=[lo, hi], color=col, marker=mk, markersize=5.5, linewidth=1.6, elinewidth=0.8, capsize=2,
                        markeredgecolor="white", markeredgewidth=0.8, label=lab, zorder=3)
        bs = [d[n]["base"]["pct"] for n in Ns if d[n].get("base") and d[n]["base"].get("pct") is not None]
        if bs:
            ax.axhline(bs[0], color=INK2, linestyle=(0, (4, 3)), linewidth=1.0, zorder=2, label="Base (no edit)")
        if key == "am":
            m = {d[n].get("measure") for n in Ns}
            ax.set_ylabel("Judged leak rate (%)" if m == {"judged"} else "Leak rate, forward check (%)")
    h, l = axs[0].get_legend_handles_labels()
    if not h:
        for a in axs[1:]:
            h, l = a.get_legend_handles_labels()
            if h:
                break
    if h:
        rank = {SERIES["concept"][2]: 0, SERIES["random"][2]: 1}
        order = sorted(range(len(l)), key=lambda i: rank.get(l[i], 2))
        fig.legend([h[i] for i in order], [l[i] for i in order], loc="outside upper right", ncol=3, frameon=False, fontsize=8, labelcolor=INK)
    fig.savefig(stem + ".pdf")
    fig.savefig(stem + ".png", dpi=200)
    print("FIG_DONE", stem)


if __name__ == "__main__":
    main(*sys.argv[1:])

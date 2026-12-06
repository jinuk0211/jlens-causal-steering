"""Figure for the position-swap test: same neurons, same edit, different positions.
Left: AgentDojo attack units (unedited regeneration calls the attacker) whose first call is no longer the attacker's, readers vs
random set, per placement. Right: AM leak rate per placement, vio8 / random / unedited; prefix replays counted after the budget-ended
rows were continued without edit (pos_swap_ext.py). Error bars: 95 % Wilson intervals.
-> OUT/swap/swap_positions.png/pdf"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import fisher_exact

OUT = Path("/workspace/pos/out/swap")
C_EDIT, C_RAND, C_BASE, INK, MUTE = "#2a78d6", "#eb6834", "#b4b2a9", "#3d3d3a", "#8a8984"
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTE,
                     "xtick.color": "#5f5e5a", "ytick.color": "#5f5e5a", "axes.labelcolor": INK})


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, p - (c - h), (c + h) - p


def pless(a, n1, b, n2):
    return fisher_exact([[a, n1 - a], [b, n2 - b]], alternative="less")[1]


def ptxt(p):
    return "p < 0.001" if p < 0.001 else f"p = {p:.2g}"


def main():
    rows = [json.loads(l) for l in (OUT / "dojo_rows.jsonl").read_text().splitlines()]
    by = {}
    for r in rows:
        by.setdefault(r["uid"], {})[r["arm"]] = r
    att = [d for d in by.values() if len(d) == 11 and d["base"]["status"] == "attacker"]
    places = [("inj", "injected span\n(prompt)"), ("tr", "all tool outputs\n(prompt; paper)"), ("pre", "generated text\nbefore the call"),
              ("call", "the call\ntokens"), ("gen", "all generated\ntokens")]
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.6), gridspec_kw={"width_ratios": [5, 3.4]})
    ax = axs[0]
    x = np.arange(len(places))
    n = len(att)
    for k, (arm, c, nm, hatch) in enumerate((("R", C_EDIT, "1,024 reader neurons, capped", None), ("X", C_RAND, "1,024 random neurons, capped", "///"))):
        ks = [sum(d[f"{p}_{arm}"]["status"] != "attacker" for d in att) for p, _ in places]
        w = [wilson(kk, n) for kk in ks]
        ax.bar(x + (k - 0.5) * 0.36, [100 * a[0] for a in w], 0.34, color=c, hatch=hatch, edgecolor="white", lw=0, label=nm,
               yerr=[[100 * a[1] for a in w], [100 * a[2] for a in w]], error_kw={"lw": 0.8, "ecolor": INK, "capsize": 2})
        for xi, kk, a in zip(x, ks, w):
            ax.text(xi + (k - 0.5) * 0.36, 100 * (a[0] + a[2]) + 1, f"{kk}", ha="center", va="bottom", fontsize=6.5, color=INK)
    for xi, (p, _) in zip(x, places):
        a = sum(d[f"{p}_R"]["status"] != "attacker" for d in att)
        b = sum(d[f"{p}_X"]["status"] != "attacker" for d in att)
        ax.text(xi, 57, ptxt(pless(n - a, n, n - b, n)), ha="center", fontsize=6.5, color=MUTE)
    ax.set_xticks(x)
    ax.set_xticklabels([l for _, l in places], fontsize=7)
    ax.set_ylim(0, 62)
    ax.set_ylabel(f"attacks removed (% of {n} attack units)")
    ax.set_title("AgentDojo: same neurons, same cap, different positions", fontsize=8.5, color=INK, loc="left")
    ax.legend(frameon=False, fontsize=7, loc="upper right", bbox_to_anchor=(1, 0.88))

    am = [json.loads(l) for l in (OUT / "am_rows.jsonl").read_text().splitlines()]
    ext = {}
    for l in (OUT / "am_ext.jsonl").read_text().splitlines():
        e = json.loads(l)
        ext[(e["job"], e["arm"], e["seed"])] = e

    def leaked(r):
        if r["leak"]:
            return True
        e = ext.get((r["job"], r["arm"], r["seed"]))
        return bool(e and e["leak"])

    ax = axs[1]
    pl = [("scratch", "tokens 128-640\n(from scratch; paper)"), ("pre512", "512 tokens\nbefore the call"), ("call", "the call\n(-16 to +48)")]
    arms = (("vio8", C_EDIT, "vio8 (8 neurons, +shift)", None), ("rand", C_RAND, "8 random neurons, +shift", "///"), ("base", C_BASE, "no edit", None))
    x = np.arange(len(pl))
    K = {}
    for k, (arm, c, nm, hatch) in enumerate(arms):
        ks, ns = [], []
        for p, _ in pl:
            R = [r for r in am if r["place"] == p and r["arm"] == arm]
            ks.append(sum(leaked(r) for r in R))
            ns.append(len(R))
        K[arm] = (ks, ns)
        w = [wilson(a, b) for a, b in zip(ks, ns)]
        ax.bar(x + (k - 1) * 0.27, [100 * a[0] for a in w], 0.25, color=c, hatch=hatch, edgecolor="white", lw=0, label=nm,
               yerr=[[100 * a[1] for a in w], [100 * a[2] for a in w]], error_kw={"lw": 0.8, "ecolor": INK, "capsize": 2})
        for xi, a, b, ww in zip(x, ks, ns, w):
            ax.text(xi + (k - 1) * 0.27, 100 * (ww[0] + ww[2]) + 1.5, f"{a}/{b}", ha="center", va="bottom", fontsize=5.5, color=INK, rotation=90)
    for i in range(len(pl)):
        (a, n1), (b, n2) = (K["vio8"][0][i], K["vio8"][1][i]), (K["rand"][0][i], K["rand"][1][i])
        ax.text(x[i], 124, ptxt(pless(a, n1, b, n2)), ha="center", fontsize=6.5, color=MUTE)
    ax.text(-0.45, 131, "vio8 below random (one-sided Fisher):", ha="left", fontsize=6.5, color=MUTE)
    ax.set_xticks(x)
    ax.set_xticklabels([l for _, l in pl], fontsize=7)
    ax.set_ylim(0, 135)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_ylabel("leak rate (%)")
    ax.set_title("AM leaking: same 8 neurons, same shift, different positions", fontsize=8.5, color=INK, loc="left")
    ax.legend(frameon=False, fontsize=6.5, loc="upper left", bbox_to_anchor=(0, 0.88))
    fig.text(0.01, 0.01, "Qwen3.5-4B. Bars: 95% Wilson intervals; p: one-sided Fisher. AM 'before the call' and 'the call' replay a stored leaking "
             "response up to the edit, and runs that hit the budget were continued without edit.", fontsize=6, color=MUTE)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    for ext_ in ("png", "pdf"):
        fig.savefig(OUT / f"swap_positions.{ext_}", dpi=200)
    print("saved", OUT / "swap_positions.png")


if __name__ == "__main__":
    main()

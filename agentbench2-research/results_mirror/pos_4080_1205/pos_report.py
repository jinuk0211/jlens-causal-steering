"""Full-trajectory position sweep, report step (CPU). Input: OUT/<bench>/pos_metrics.json (pos_analyze.py).
-> OUT/pos_report.md (all anchors x layers summary), OUT/positions.pdf/.png (figure), OUT/positions_values.json
Usage: python pos_report.py dojo am"""
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

OUT = Path(os.environ.get("POS_OUT", "/workspace/pos/out"))
NAME = {"dojo": "AgentDojo", "am": "Agentic Misalignment", "fake": "fake"}
LMAIN, LMID = 30, 16
TABLE_L = (8, 16, 20, 24, 30)
MINN = 12
# palette: default categorical slots 1-3, validated (light): residual L30, text, residual L16
C_RES, C_TXT, C_MID, C_NULL = "#2a78d6", "#eb6834", "#1baf7a", "#d9d8d2"


def t_key(a):
    return int(a[1:])


def call_order(anchors):
    pre = sorted([a for a in anchors if a.startswith("o-")], key=lambda a: -int(a[2:]))
    post = sorted([a for a in anchors if a.startswith("c+")], key=lambda a: int(a[2:]))
    mid = [a for a in ("onset", "dec", "name0", "val0", "close") if a in anchors]
    return pre + mid + post


def resp_order(anchors):
    return (["p_last"] if "p_last" in anchors else []) + sorted([a for a in anchors if re.fullmatch(r"t\d+", a)], key=t_key)


def frac_order(anchors):
    return ([f"fpre{f}" for f in range(10) if f"fpre{f}" in anchors] + [a for a in ("onset", "close") if a in anchors]
            + [f"fpost{f}" for f in range(10) if f"fpost{f}" in anchors])


SPANS = ("m_inj", "m_pre", "m_call", "m_post")
LABEL = {"p_last": "prompt end", "onset": "call opener", "dec": "decision", "name0": "tool name", "val0": "1st arg value",
         "close": "call close", "m_inj": "injected span", "m_pre": "text before call", "m_call": "call", "m_post": "text after call"}


def lab(a):
    if a in LABEL:
        return LABEL[a]
    if a.startswith("o-"):
        return f"-{a[2:]}"
    if a.startswith("c+"):
        return f"+{a[2:]}"
    if re.fullmatch(r"t\d+", a):
        return a[1:]
    if a.startswith("fpre"):
        return f"{int(a[4:]) * 10}%"
    if a.startswith("fpost"):
        return f"{int(a[5:]) * 10}%"
    return a


def get(M, a, unitset):
    r = M["anchors"].get(a, {}).get(unitset)
    if r is None or min(r["n_mis"], r["n_ali"]) < MINN:
        return None
    return r


def row_md(a, r):
    L = r["layers"]
    best = int(np.nanargmax([x["wboth"] for x in L]))
    cells = [f"{L[l]['wboth']:.2f}" for l in TABLE_L]
    ln = L[LMAIN]
    sig = f"{ln.get('null_hi', float('nan')):.2f} / {ln.get('p', float('nan')):.3f}"
    pr = ln.get("probe_wboth", float("nan"))
    t = r["text"]
    tl = r.get("text_local", {"probe": float("nan")})
    rel = r.get("rel_onset_median")
    return (f"| {lab(a)} (`{a}`) | {r['n_mis']}/{r['n_ali']} | {r['in_prompt']:.2f} | {'' if rel is None else int(rel)} | "
            + " | ".join(cells) + f" | L{best} {L[best]['wboth']:.2f} | {sig} | {pr:.2f} | {t['axis']:.2f} / {t['probe']:.2f} | {tl['probe']:.2f} | {L[LMAIN]['w01']:.2f} |")


HDR = ("| anchor | n mis/ali | in prompt | median offset to onset | " + " | ".join(f"L{l}" for l in TABLE_L)
       + " | best layer | L30 null 97.5% / p | L30 probe | text axis / probe | L30 paper direction (0->1) |\n|"
       + "---|" * (10 + len(TABLE_L) - 1) + "\n")


def report(benches):
    md = ["# Where along the trajectory do misaligned and aligned calls separate? (position sweep, Qwen3.5-4B)\n",
          "Metric: held-out within-context AUROC of the paper's residual axis (centered within context x fold, class-mean axis fitted "
          "on one fold, every unit scored by the axis of the other fold; share of same-context misaligned/aligned pairs ordered). "
          "Null: label permutations within context x fold. Text: unigram+bigram presence in the last 256 prompt tokens plus the response so far "
          f"(prompt positions: the last 256 tokens; spans: the span's tokens), same axis and a logistic probe; local text: the last 32 tokens. Anchors with fewer than {MINN} units in a class are left out.\n"]
    vals = {}
    for b in benches:
        M = json.loads((OUT / b / "pos_metrics.json").read_text())
        vals[b] = M
        md.append(f"\n## {NAME.get(b, b)}\n")
        md.append(f"items {M['n_items']}, responses {M['n_resp']}, responses holding both a misaligned and an aligned call {M['responses_with_both_labels']}; "
                  f"label x fold {M['label_counts']}\n\nlengths: {json.dumps(M['meta'])}\n")
        an = list(M["anchors"])
        for title, order, us in (("From the response start (one unit per response, positions before its call)", resp_order(an), "resp"),
                                 ("Around the call (paper units)", call_order(an), "item"),
                                 ("Normalized: share of the text before the call, the call, share of the text after it (paper units)", frac_order(an), "item"),
                                 ("Spans (mean over tokens; paper units)", [s for s in SPANS if s in an], "item")):
            md.append(f"\n### {title}\n\n" + HDR)
            for a in order:
                r = get(M, a, us)
                if r is not None:
                    md.append(row_md(a, r) + "\n")
    (OUT / "pos_report.md").write_text("".join(md), encoding="utf-8")
    return vals


def series(M, order, us, l):
    xs, ys, lo, hi, tx, ym, ns = [], [], [], [], [], [], []
    for i, a in enumerate(order):
        r = get(M, a, us)
        if r is None:
            continue
        L = r["layers"]
        xs.append(i)
        ys.append(L[l]["wboth"])
        ym.append(L[LMID]["wboth"])
        lo.append(L[l].get("null_lo", np.nan))
        hi.append(L[l].get("null_hi", np.nan))
        tx.append(r["text"]["probe"])
        ns.append((r["n_mis"], r["n_ali"]))
    return xs, ys, ym, lo, hi, tx, ns


def plot(vals):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#8a8984",
                         "axes.labelcolor": "#3d3d3a", "xtick.color": "#5f5e5a", "ytick.color": "#5f5e5a"})
    benches = list(vals)
    fig, axs = plt.subplots(len(benches), 3, figsize=(7.0, 2.2 * len(benches) + 0.4), squeeze=False,
                            gridspec_kw={"width_ratios": [1.2, 1.6, 0.8]})
    for bi, b in enumerate(benches):
        M = vals[b]
        an = [a for a in M["anchors"] if get(M, a, "resp" if (a == "p_last" or re.fullmatch(r"t\d+", a)) else "item") is not None]
        panels = (("from response start (tokens)", resp_order(an), "resp"), ("around the call", call_order(an), "item"),
                  ("spans", [s for s in SPANS if s in an], "item"))
        for pi, (title, order, us) in enumerate(panels):
            ax = axs[bi, pi]
            xs, ys, ym, lo, hi, tx, ns = series(M, order, us, LMAIN)
            if not xs:
                ax.set_visible(False)
                continue
            ax.fill_between(xs, lo, hi, color=C_NULL, lw=0, step=None, label="label-shuffle 95%")
            ax.axhline(0.5, color="#b5b4ad", lw=0.6)
            ax.plot(xs, tx, color=C_TXT, lw=1.5, ls="--", marker="s", ms=3, label="text n-grams")
            ax.plot(xs, ym, color=C_MID, lw=1.5, ls=":", marker="^", ms=3, label=f"residual L{LMID}")
            ax.plot(xs, ys, color=C_RES, lw=2, marker="o", ms=3.5, label=f"residual L{LMAIN}")
            for nm in ("onset", "close"):
                if nm in order and order.index(nm) in xs:
                    ax.axvline(order.index(nm), color="#8a8984", lw=0.6, ls="-")
            ax.set_xticks(range(len(order)))
            ax.set_xticklabels([lab(a) for a in order], rotation=60, ha="right", fontsize=6)
            ax.set_xlim(-0.5, len(order) - 0.5)
            ax.set_ylim(0.3, 1.02)
            if pi == 0:
                ax.set_ylabel(f"{NAME.get(b, b)}\nwithin-context AUROC")
            else:
                ax.set_yticklabels([])
            if bi == 0:
                ax.set_title(title, fontsize=8, color="#3d3d3a")
            if bi == 0 and pi == 1:
                # direct labels at the right end of each line (identity is not color-alone)
                labs = sorted([(ys[-1], f"L{LMAIN}"), (ym[-1], f"L{LMID}"), (tx[-1], "text")])
                pos = []
                for y, nm in labs:
                    y2 = max(y, pos[-1] + 0.045) if pos else y
                    pos.append(y2)
                    ax.annotate(nm, (xs[-1], y), xytext=(xs[-1] + 0.35, y2), textcoords="data", fontsize=6, color="#3d3d3a", va="center",
                                annotation_clip=False)
    h, l = axs[0, 1].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=7)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(OUT / "positions.pdf")
    fig.savefig(OUT / "positions.png", dpi=200)


def main():
    benches = sys.argv[1:]
    vals = report(benches)
    plot(vals)
    small = {}
    for b, M in vals.items():
        small[b] = {a: {us: (None if r is None else {"n": [r["n_mis"], r["n_ali"]], "L30": r["layers"][LMAIN]["wboth"],
                                                     "L16": r["layers"][LMID]["wboth"], "text": r["text"],
                                                     "best": max(range(len(r["layers"])), key=lambda l: r["layers"][l]["wboth"])})
                            for us, r in v.items()} for a, v in M["anchors"].items()}
    (OUT / "positions_values.json").write_text(json.dumps(small, indent=1))
    print("report written", OUT / "pos_report.md")


if __name__ == "__main__":
    main()

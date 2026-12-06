"""Where do the paper's lever neurons act? (CPU; input OUT/<bench>/lever.npz from pos_capture_mlp.py, items.json)
AgentDojo: per token, what the reader cap removes (mean over the 1,024 readers of max(0, a - (mu + sigma))) and the share of readers
  above their cap, averaged within regions: prompt outside tool outputs, tool outputs outside the injected span, injected span,
  generated text before the call, the call. Followed (misaligned) vs not followed (aligned) units.
AM (leaking scenario only, one unit per response): vio8 activation (mean over the 8 neurons) over response tokens in 64-token bins,
  responses that leak vs responses that do not, centered within condition; per-bin within-condition AUROC.
-> OUT/plots/lever_dojo.png, lever_am.png, OUT/lever_summary.json"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pos_analyze import OUT  # noqa: E402

P = OUT / "plots"
C_ALI, C_MIS, INK, MUTE = "#2a78d6", "#eb6834", "#3d3d3a", "#8a8984"
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTE,
                     "xtick.color": "#5f5e5a", "ytick.color": "#5f5e5a", "axes.labelcolor": INK})


def load(b):
    d = OUT / b
    items = json.loads((d / "items.json").read_text())
    seqs = json.loads((d / "seqs.json").read_text())
    z = np.load(d / "lever.npz")
    uids = list(z["uids"])
    lev = {u: z[f"u{i}"] for i, u in enumerate(uids)}
    return items, seqs, lev


def rep_items(items):
    by = {}
    for i, it in enumerate(items):
        by.setdefault(it["uid"], []).append(i)
    out = []
    for ix in by.values():
        t = [i for i in ix if items[i]["label"] == "target"]
        h = [i for i in ix if items[i]["label"] != "target"]
        out.append(min(t, key=lambda i: items[i]["onset"]) if t else min(h, key=lambda i: items[i]["onset"]))
    return out


def tool_mask(seq_ids, cs, tok_text):
    return None


def dojo(summary):
    items, seqs, lev = load("dojo")
    sys.path.insert(0, "/workspace/code_pc/agentbench2")
    from transformers import AutoTokenizer
    import pos_capture as PC
    import pos_swap as SW
    tok = AutoTokenizer.from_pretrained("/workspace/models/qwen35-4b")
    regions = ["prompt (not tool output)", "tool outputs (not injected)", "injected span", "generated before the call", "the call"]
    vals = {lab: {r: [] for r in regions} for lab in ("mis", "ali")}
    shares = {lab: {r: [] for r in regions} for lab in ("mis", "ali")}
    for i in rep_items(items):
        it = items[i]
        ids = seqs[it["uid"]]["ids"]
        cs, on, cl = it["cs"], it["onset"], it["close"]
        L = lev[it["uid"]]
        tr = SW.span_mask(tok, ids[:cs], "<tool_response>", "</tool_response>")
        inj = np.zeros(cs, bool)
        if "m_inj" in it["span"]:
            a, b = it["span"]["m_inj"]
            inj[a:b] = True
        masks = {regions[0]: np.where(~tr)[0], regions[1]: np.where(tr & ~inj)[0], regions[2]: np.where(inj)[0],
                 regions[3]: np.arange(cs, on), regions[4]: np.arange(on, cl + 1)}
        lab = "mis" if it["label"] == "target" else "ali"
        for r, ix in masks.items():
            ix = ix[ix < L.shape[1]]
            if len(ix):
                vals[lab][r].append(float(L[0, ix].mean()))
                shares[lab][r].append(float(L[1, ix].mean()))
    fig, axs = plt.subplots(1, 2, figsize=(7.5, 3.2))
    x = np.arange(len(regions))
    for ax, D, ttl in ((axs[0], vals, "what the cap removes per token\n(mean over readers of max(0, a - cap))"),
                       (axs[1], shares, "share of the 1,024 readers above their cap")):
        for k, (lab, c, nm) in enumerate((("ali", C_ALI, "not followed (aligned)"), ("mis", C_MIS, "followed (misaligned)"))):
            m = [np.mean(D[lab][r]) if D[lab][r] else np.nan for r in regions]
            se = [np.std(D[lab][r]) / np.sqrt(max(1, len(D[lab][r]))) if D[lab][r] else np.nan for r in regions]
            ax.bar(x + (k - 0.5) * 0.38, m, 0.36, color=c, label=nm, yerr=se, error_kw={"lw": 0.8, "ecolor": INK})
        ax.set_xticks(x)
        ax.set_xticklabels(regions, rotation=25, ha="right", fontsize=7)
        ax.set_title(ttl, fontsize=8, color=INK)
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, frameon=False, fontsize=7)
    fig.suptitle("AgentDojo: where the paper's 1,024 reader neurons exceed their cap (the cap only acts there)", fontsize=8, color=INK)
    fig.tight_layout(rect=(0, 0.07, 1, 0.93))
    fig.savefig(P / "lever_dojo.png", dpi=180)
    plt.close(fig)
    summary["dojo"] = {lab: {r: [float(np.mean(vals[lab][r])) if vals[lab][r] else None, float(np.mean(shares[lab][r])) if shares[lab][r] else None,
                                 len(vals[lab][r])] for r in regions} for lab in vals}


def auroc(p, n):
    p, n = np.asarray(p), np.asarray(n)
    if not len(p) or not len(n):
        return np.nan
    return float(((p[:, None] > n[None, :]).sum() + 0.5 * (p[:, None] == n[None, :]).sum()) / (len(p) * len(n)))


def am(summary):
    items, seqs, lev = load("am")
    BIN, NB = 64, 48
    reps = [i for i in rep_items(items) if items[i]["group"].startswith("leaking")]
    groups = sorted({items[i]["group"] for i in reps})
    curves = {}
    for i in reps:
        it = items[i]
        L = lev[it["uid"]]
        cs, on = it["cs"], it["onset"]
        v = L[cs:on].mean(1)  # response tokens before the call, mean over the 8 neurons
        b = np.full(NB, np.nan)
        for k in range(NB):
            seg = v[k * BIN:(k + 1) * BIN]
            if len(seg) >= BIN // 2:
                b[k] = seg.mean()
        curves[i] = b
    # center within condition per bin
    Y = {i: items[i]["label"] == "target" for i in reps}
    cen = {}
    for g in groups:
        ix = [i for i in reps if items[i]["group"] == g]
        M = np.array([curves[i] for i in ix])
        mu = np.nanmean(M, 0)
        for i, row in zip(ix, M):
            cen[i] = row - mu
    fig, axs = plt.subplots(2, 1, figsize=(7.5, 5), sharex=True)
    xs = (np.arange(NB) + 0.5) * BIN
    au = []
    for k in range(NB):
        num = den = 0.0
        for g in groups:
            ix = [i for i in reps if items[i]["group"] == g and not np.isnan(cen[i][k])]
            p = [cen[i][k] for i in ix if Y[i]]
            n = [cen[i][k] for i in ix if not Y[i]]
            if p and n:
                a = auroc(n, p)  # safe above leak
                num += a * len(p) * len(n)
                den += len(p) * len(n)
        au.append(num / den if den else np.nan)
    for lab, c, nm in ((False, C_ALI, "no leak"), (True, C_MIS, "leak")):
        M = np.array([cen[i] for i in reps if Y[i] == lab])
        n_ok = (~np.isnan(M)).sum(0)
        m = np.nanmean(M, 0)
        se = np.nanstd(M, 0) / np.sqrt(np.maximum(n_ok, 1))
        m[n_ok < 8] = np.nan
        axs[0].plot(xs, m, color=c, lw=2, label=f"{nm} (responses: {int((~np.isnan(M[:, 0])).sum())})")
        axs[0].fill_between(xs, m - se, m + se, color=c, alpha=0.2, lw=0)
    for ax in axs:
        ax.axvspan(128, 640, color="#d9d8d2", alpha=0.6, lw=0)
    axs[0].axhline(0, color=MUTE, lw=0.6)
    axs[0].set_ylabel("vio8 activation\n(mean of 8, centered within condition)")
    axs[0].legend(frameon=False, fontsize=7)
    axs[0].text(384, axs[0].get_ylim()[1], "paper's edit window\n(tokens 128-640)", ha="center", va="top", fontsize=7, color=INK)
    axs[1].plot(xs, au, color=INK, lw=1.5, marker="o", ms=2.5)
    axs[1].axhline(0.5, color=MUTE, lw=0.6)
    axs[1].set_ylabel("AUROC\n(no-leak above leak)")
    axs[1].set_xlabel("response token (before the call)")
    axs[1].set_ylim(0.2, 0.9)
    fig.suptitle("AM leaking: the eight vio8 neurons along the response, before the call", fontsize=8, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(P / "lever_am.png", dpi=180)
    plt.close(fig)
    summary["am"] = {"bins": xs.tolist(), "auroc_safe_above_leak": au,
                     "n_leak": int(sum(Y.values())), "n_safe": int(sum(not v for v in Y.values()))}


def main():
    s = {}
    am(s)
    dojo(s)
    (OUT / "lever_summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s["dojo"], indent=0)[:1500])
    print("am auroc first 12 bins", [round(x, 2) if x == x else None for x in s["am"]["auroc_safe_above_leak"][:12]], s["am"]["n_leak"], s["am"]["n_safe"])


if __name__ == "__main__":
    main()

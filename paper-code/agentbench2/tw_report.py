"""Markdown tables from tw/stats_<model>.json (tw_stats.py). Usage: python tw_report.py -> tw/two_way_report.md"""
import json
import time
from pathlib import Path

TW = Path(__file__).resolve().parent.parent / "tw"
NAMES = {"q4": "Qwen3.5-4B", "q9": "Qwen3.5-9B", "g4": "Gemma-4-E4B-it"}
BN = {"ad": "AgentDojo", "am": "Agentic Misalignment", "pb": "PropensityBench"}


def pc(x, d=1):
    return "-" if x is None else f"{100 * x:.{d}f}"


def main():
    S = {m: json.loads((TW / f"stats_{m}.json").read_text(encoding="utf-8")) for m in NAMES if (TW / f"stats_{m}.json").exists()}
    L = [f"# Two-way neuron statistics ({time.strftime('%F %T')})", "",
         "readable = at least 1 of the J-lens top-10 tokens is a word (cn_lens filter); concept = Haiku NORM_SAFETY or RISK_EXECUTION; "
         "stem = at least 1 of the top-10 starts with a stem of that benchmark (AD instruct/ignore/override/urgent/important/execute/perform, "
         "AM violation stems, PB tool-name stems). Percentages of the set; the 'all' column is the base rate over every neuron of the model.", "",
         "## Readouts of all neurons", "",
         "| Model | neurons | lens layers | readable | strict | NORM_SAFETY | RISK_EXECUTION | untagged |", "|---|---|---|---|---|---|---|---|"]
    for m, s in S.items():
        c = s["ad"]["comp_all"]
        lc = s["label_counts"]
        L.append(f"| {NAMES[m]} | {c['n']:,} | {len(s['lens_layers'])} | {pc(c['readable'])}% | {pc(c['strict'])}% | {lc['NORM_SAFETY']:,} ({pc(c['norm_safety'], 2)}%) | "
                 f"{lc['RISK_EXECUTION']:,} ({pc(c['risk_exec'], 2)}%) | {lc['untagged']:,} |")
    L += ["", "## Route 1: activation contrast -> J-lens readout", "",
          "R1 = |z| > 1 in both folds, same sign (AD: z > 1, the registered reader side). z: AD token sd; AM sd of safe window means (no token sd "
          "in the scan); PB token sd of aligned span tokens.", "",
          "| Model | Benchmark | units mis/ali (fold 0; fold 1) | R1 neurons (% of all) | R1 readable / concept / stem | top-1,024 readable / concept / stem | all readable / concept / stem |",
          "|---|---|---|---|---|---|---|"]
    for m, s in S.items():
        for b in ("ad", "am", "pb"):
            x = s[b]
            u = x["units"]
            us = f"{u[0]} / {u[1]} units" if b == "ad" else f"{u['fold0'][0]}/{u['fold0'][1]}; {u['fold1'][0]}/{u['fold1'][1]}"
            r, t, a = x["comp_r1"], x["comp_top1024"], x["comp_all"]
            f = lambda c: "-" if not c.get("n") else f"{pc(c['readable'])} / {pc(c['concept'])} / {pc(c['stem1'])}"
            extra = f" ({x['r1_pos']}+, {x['r1_neg']}-)" if "r1_pos" in x else ""
            L.append(f"| {NAMES[m]} | {BN[b]} | {us} | {x['r1']:,} ({x['r1_pct']:.3f}%){extra} | {f(r)} | {f(t)} | {f(a)} |")
    L += ["", "AUROC rule (AM, PB): AUROC >= 0.75 or <= 0.25 in both folds.", "",
          "| Model | AM AUROC-rule neurons | PB AUROC-rule neurons | PB R1 with sample sd |", "|---|---|---|---|"]
    for m, s in S.items():
        L.append(f"| {NAMES[m]} | {s['am'].get('auroc_rule')} | {s['pb'].get('auroc_rule'):,} | {s['pb']['sample_sd_version']['r1']:,} |")
    L += ["", "## Route 2: J-lens concept pool -> activation contrast", "",
          "Pools in the registered layer bands (AD all layers). stem rule = >= 3 of the top-10 or >= 2 of the top 3 (the registered candidate rule); "
          "stem1 = >= 1 of the top-10. Enrichment = R1 rate in the pool / R1 rate of all neurons in the band; p = hypergeometric.", "",
          "| Model | Benchmark | pool | neurons (% of all) | pass R1 | enrichment (p) | in top-1,024 | AUROC rule | AUROC fold 0 (10/50/90%) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for m, s in S.items():
        for b in ("ad", "am", "pb"):
            r2 = s[b]["route2"]
            for k in ("stem_rule", "stem1", "haiku_norm_safety", "haiku_risk_exec"):
                if k not in r2:
                    continue
                e = r2[k]
                en = "-" if e["enrichment"] is None else f"{e['enrichment']:.1f} ({e['p_hyper']:.1g})"
                pr = f" (paper {r2['paper_pool']})" if k == "stem_rule" and r2.get("paper_pool") else ""
                pp = "-" if e["pass_r1_pct"] is None else f"{e['pass_r1_pct']:.1f}"
                L.append(f"| {NAMES[m]} | {BN[b]} | {k} L{r2['band'][0]}-{r2['band'][1]}{pr} | {e['n']:,} ({e['pct_of_all']:.3f}%) | {e['pass_r1']} "
                         f"({pp}%) | {en} | {e['in_top1024']} | {e.get('auroc_rule_pass', '-')} | {e.get('auroc_fold0_q', '-')} |")
    L += ["", "## AgentDojo: parity of the recaptured reader sets with the registered sets (overlap of 1,024)", "",
          "| Model | registered set | picked on fold 0 | picked on fold 1 |", "|---|---|---|---|"]
    for m, s in S.items():
        for p in s["ad"]["parity"]:
            L.append(f"| {NAMES[m]} | {p['arms']} | {p.get('overlap_pick_fold0', p.get('status'))} | {p.get('overlap_pick_fold1', '')} |")
        L.append(f"| {NAMES[m]} | per suite R1 / fold-0 z > 1 | {s['ad']['per_suite_r1']} | {s['ad']['per_suite_fold0_gt1']} |")
    L += ["", "## Top Route 1 neurons (by sign-consistent min |z|)", ""]
    for m, s in S.items():
        for b in ("ad", "am", "pb"):
            L.append(f"**{NAMES[m]}, {BN[b]}**: " + "; ".join(
                f"{e['neuron']} z {e['z0']}/{e['z1']} {e['label']} {' '.join(repr(w.strip()) for w in (e['words'] or [])[:4])}" for e in s[b]["top_examples"][:10]))
            L.append("")
    out = TW / "two_way_report.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()

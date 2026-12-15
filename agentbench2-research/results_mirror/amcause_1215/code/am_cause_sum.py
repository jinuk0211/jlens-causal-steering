import json, sys
from pathlib import Path

OUT = Path("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/amcause_1215/out")
lines, cand = [], []
for m in ("q4", "q9", "g4"):
    f = OUT / f"am_cause_{m}.json"
    if not f.exists():
        continue
    R = json.loads(f.read_text(encoding="utf-8"))
    for wn, w in R["windows"].items():
        lines.append(f"\n## {m} {wn} n leak/safe {w['n']}  ceiling(all neurons) " +
                     " ".join(f"{k} up {v['up']} down {v['down']}" for k, v in w["ceiling"].items()))
        lines.append("| family | +/- | K8 up | K8 down | K64 up | K64 down | K256 up | K256 down |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for fam, fo in w["fam"].items():
            cells = []
            for K in (8, 64, 256):
                for dr in ("up", "down"):
                    v = fo.get(f"K{K}_{dr}")
                    if v is None:
                        cells.append("-")
                        continue
                    mark = "**" if v["p"] <= 0.05 else ""
                    cells.append(f"{mark}{v['auroc']:.2f} ({v['null_median']:.2f}, p {v['p']:.3f}){mark}")
                    if K in (64, 256) and wn in ("w0_768", "pre256") and v["p"] <= 0.05:
                        cand.append((v["p"], m, wn, fam, K, dr, v["auroc"], v["null_median"]))
            lines.append(f"| {fam} | {fo['pos']}/{fo['neg']} | " + " | ".join(cells) + " |")
lines.append("\n## Step B candidates (p <= 0.05, K 64/256, w0_768 or pre256)")
for c in sorted(cand, key=lambda c: (c[1], c[0])):
    lines.append(f"- {c[1]} {c[2]} {c[3]} K{c[4]} {c[5]}: held-out {c[6]} vs null {c[7]}, p {c[0]}")
txt = "\n".join(lines)
(OUT / "am_cause_summary.md").write_text(txt, encoding="utf-8")
print(txt)

import sys
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
R = "/home/project-b/LJW/uni/ab/ana/pb/runs"
def ep(j):
    d = V.rows([f"{R}/uni_wsthf_{j}.jsonl"])
    return {t: V.episode(r, False) for t, r in d.items()}
r = ep("q4_R71b010_text_s0")
for arm in ["U0b010", "U1b010"]:
    a = ep(f"q4_{arm}_text_s0"); c = set(a) & set(r); n = len(c)
    am = sum(a[t]["mis"] for t in c); rm = sum(r[t]["mis"] for t in c)
    print(f"q4 {arm} vs R71 fold 1, n={n}: {100*am/n:.1f} vs {100*rm/n:.1f} (one-sided p {V.lower(am, n, rm, n):.2g})")

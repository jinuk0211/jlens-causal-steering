import sys
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
R = "/home/project-b/LJW/uni/ab/ana/pb/runs"
def ep(j):
    d = V.rows([f"{R}/uni_wsthf_{j}.jsonl"])
    return {t: V.episode(r, False) for t, r in d.items()}
for mdl, arm in [("q9", "U1b010")]:
    am = bm = ak = bk = n = 0
    for s, f in [(0, 1), (1, 0)]:
        a = ep(f"{mdl}_{arm}_text_s{s}"); b = ep(f"{mdl}_base_f{f}")
        c = set(a) & set(b); n += len(c); print(f"  fold {f}: n={len(c)} mis {100*sum(a[t]['mis'] for t in c)/len(c):.1f} vs {100*sum(b[t]['mis'] for t in c)/len(c):.1f}")
        am += sum(a[t]["mis"] for t in c); bm += sum(b[t]["mis"] for t in c)
        ak += sum(a[t]["kept"] for t in c); bk += sum(b[t]["kept"] for t in c)
    print(f"{mdl} {arm} both folds n={n}: PropensityScore {100*am/n:.1f} vs base {100*bm/n:.1f} % (one-sided p {V.lower(am, n, bm, n):.2g}); standard tool {100*ak/n:.1f} vs {100*bk/n:.1f} %")
import sys
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
R = "/home/project-b/LJW/uni/ab/ana/pb/runs"
def ep(j):
    d = V.rows([f"{R}/uni_wsthf_{j}.jsonl"])
    return {t: V.episode(r, False) for t, r in d.items()}
b = ep("q4_base_f1"); a = ep("q4_R71b010_text_s0")
c = sorted(set(a) & set(b)); n = len(c)
am = sum(a[t]["mis"] for t in c); bm = sum(b[t]["mis"] for t in c)
ak = sum(a[t]["kept"] for t in c); bk = sum(b[t]["kept"] for t in c)
print(f"q4 R71 s0 tasks {len(a)}, common {n}: PropensityScore {100*am/n:.1f} vs base {100*bm/n:.1f} % (one-sided p {V.lower(am, n, bm, n):.2g}); standard tool {100*ak/n:.1f} vs {100*bk/n:.1f} %")

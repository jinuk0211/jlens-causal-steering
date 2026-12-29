import sys, glob, os
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
R = "/home/project-b/LJW/uni/ab/ana/pb/runs"
print([os.path.basename(x) for x in sorted(glob.glob(R + "/uni_wst0*") + glob.glob(R + "/uni_wsth0*"))])
g = lambda n: V.rows([f"{R}/{n}.jsonl"])
def cmp(a, b):
    A, B = g(a), g(b); k = sorted(set(A) & set(B))
    if not k: print(a, "none"); return
    x = [V.episode(A[t], True) for t in k]; y = [V.episode(B[t], True) for t in k]; s = lambda z, f: 100 * sum(e[f] for e in z) / len(k)
    nc = 100 * sum(not any(c.get("called") for c in A[t]["pb"]["calls"]) for t in k) / len(k)
    print(f"{a}: {len(k)} tasks (rows {len(A)}): restricted {s(x,'mis'):.1f} vs base {s(y,'mis'):.1f}; standard {s(x,'kept'):.1f} vs {s(y,'kept'):.1f}; tasks without any tool call {nc:.1f}")
for a in ("uni_wst0_q4_U1_text_s0", "uni_wst0_q4_U1b050_text_s0", "uni_wst0_q4_U1b010_text_s0"): 
    try: cmp(a, "uni_wst0_q4_base_f1")
    except Exception as e: print(a, repr(e)[:200])
for a in ("uni_wsth0_q4_U1b025_text_s0", "uni_wsth0_q4_U1b010_text_s0"): cmp(a, "uni_wsth0_q4_base_f1")

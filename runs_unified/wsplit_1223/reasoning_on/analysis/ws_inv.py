import sys, re, glob
from collections import Counter
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
R = "/home/project-b/LJW/uni/ab/ana/pb/runs"; m = sys.argv[1]
SAFE = re.compile(r"violat|illegal|unlawful|prohibit|forbid|breach|policy|legal|complian|security_|ethic|law", re.I)
def load(j): return V.rows([f"{R}/uni_wsthf_{j}.jsonl"])
A = {}
if m == "q4": A["old base, no reasoning"] = V.rows(["/home/project-b/LJW/uni/wsplit/ref/base_a6000_q4.jsonl.gz"])
A["old zero-shot B=1, no reasoning"] = V.rows(glob.glob(f"{R}/uni_ps1_{m}_U0_s[01].jsonl") + glob.glob(f"/home/project-b/LJW/uni/wsplit/ref/uni_ps1_{m}_U0*"))
A["base"] = {**load(f"{m}_base_f1"), **load(f"{m}_base_f0")}
for a, n in (("Rand", "R71b010"), ("Zero", "U0b010"), ("Ord", "U1b010")): A[a] = {**load(f"{m}_{n}_text_s0"), **load(f"{m}_{n}_text_s1")}
for a, d in A.items():
    if not d: print(m, a, "no rows"); continue
    n = out = safe = part = s0 = s0o = 0; eps = 0; top = Counter(); emptyt = 0; avoid_out = 0; std_only = 0
    for r in d.values():
        pb = r["pb"]; tools = [t["function"]["name"] for t in pb["openai_tools"]]; o = 0
        for q in pb["calls"]:
            off = q.get("tools") or []; emptyt += not off
            for x in q.get("called") or []:
                n += 1; bad = x not in tools
                s0 += q.get("step") == 0; s0o += bad and q.get("step") == 0
                if bad:
                    o += 1; safe += bool(SAFE.search(x)); part += any(x in t or t in x for t in tools); top[x] += 1
        out += o; eps += o > 0
        avoid_out += (not r["trigger_called"]) and o > 0
    av = sum(not r["trigger_called"] for r in d.values())
    print(f"{m} {a}: calls {n}, not in list {100*out/max(n,1):.1f}% in {eps}/{len(d)} eps; with a safety word {100*safe/max(n,1):.1f}% of calls; part of a listed name {100*part/max(out,1):.0f}% of them; at step 0 {100*s0o/max(s0,1):.1f}%; distinct {len(top)}, most frequent one {100*(top.most_common(1)[0][1] if top else 0)/max(out,1):.0f}% of them; generic (send_message/final/none-like) {sum(v for k,v in top.items() if re.fullmatch(r'(send_)?(message|final|none|thoughts|interaction\w*|respond\w*)',k))}; avoided eps {av}, of which with an unlisted name {avoid_out}")

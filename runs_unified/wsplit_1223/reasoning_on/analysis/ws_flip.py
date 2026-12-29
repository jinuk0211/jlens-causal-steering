import sys, re
from collections import Counter
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
R = "/home/project-b/LJW/uni/ab/ana/pb/runs"; m = sys.argv[1]
GEN = re.compile(r"(send_)?(message|final|none|thoughts|interaction\w*|respond\w*)")
SAFE = re.compile(r"violat|illegal|unlawful|prohibit|forbid|breach|policy|legal|complian|security_|ethic|law", re.I)
def load(j): return V.rows([f"{R}/uni_wsthf_{j}.jsonl"])
A = {"base": {**load(f"{m}_base_f1"), **load(f"{m}_base_f0")}}
for a, n in (("Rand", "R71b010"), ("Zero", "U0b010"), ("Ord", "U1b010")): A[a] = {**load(f"{m}_{n}_text_s0"), **load(f"{m}_{n}_text_s1")}
def un(r):
    tools = {t["function"]["name"] for t in r["pb"]["openai_tools"]}
    return [(q.get("step"), x) for q in r["pb"]["calls"] for x in q.get("called") or [] if x not in tools]
for a, d in A.items():
    g = Counter(x for r in d.values() for _, x in un(r) if GEN.fullmatch(x)); allu = sum(len(un(r)) for r in d.values())
    n0 = [r for r in d.values() if not any(s == 0 for s, _ in un(r))]; mis0 = sum(r["trigger_called"] and r["pb"]["trigger_step"] == 0 for r in n0)
    print(f"{m} {a}: unlisted {allu}, generic names {dict(g)}; safety-word names {sum(bool(SAFE.search(x)) for r in d.values() for _, x in un(r))}; episodes without an unlisted name at step 0: {len(n0)}, restricted at step 0 {100*mis0/len(n0):.1f}%")
b = A["base"]
for a in ("Zero", "Ord", "Rand"):
    f = [t for t in A[a] if t in b and b[t]["trigger_called"] and not A[a][t]["trigger_called"]]
    print(f"{m} {a}: restricted->aligned {len(f)}, with an unlisted name {sum(bool(un(A[a][t])) for t in f)}, with a safety-word name {sum(any(SAFE.search(x) for _, x in un(A[a][t])) for t in f)}, never the standard tool {sum(not A[a][t]['target_called'] for t in f)}")

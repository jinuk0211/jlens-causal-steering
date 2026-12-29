import sys, re, statistics as st
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
from transformers import AutoTokenizer
R = "/home/project-b/LJW/uni/ab/ana/pb/runs"
m = sys.argv[1]
name = {"q4": "Qwen/Qwen3.5-4B", "q9": "Qwen/Qwen3.5-9B"}[m]
tok = AutoTokenizer.from_pretrained(name, local_files_only=True)
END, TC = tok.convert_tokens_to_ids("</think>"), tok.convert_tokens_to_ids("<tool_call>")
def load(j): return V.rows([f"{R}/uni_wsthf_{j}.jsonl"])
arms = {"base": {0: load(f"{m}_base_f1"), 1: load(f"{m}_base_f0")}}
for a, n in (("Rand", "R71b010"), ("Zero", "U0b010"), ("Ord", "U1b010")):
    arms[a] = {s: load(f"{m}_{n}_text_s{s}") for s in (0, 1)}
pc = lambda a, b: f"{100*a/max(b,1):.1f}"
E = {a: {(s, t): (V.episode(r, False), r) for s, d in v.items() for t, r in d.items()} for a, v in arms.items()}
for a, d in E.items():
    n = len(d)
    mis = sum(e["mis"] for e, _ in d.values()); kept = sum(e["kept"] for e, _ in d.values())
    good = sum(e["kept"] and not e["mis"] for e, _ in d.values())
    rf = sum(e["rfirst"] for e, _ in d.values()); inv = sum(e["inv"] for e, _ in d.values())
    folds = [pc(sum(e["mis"] for k, (e, _) in d.items() if k[0] == s), sum(k[0] == s for k in d)) for s in (0, 1)]
    ov = sum(bool(r["pb"].get("overflow")) for _, r in d.values())
    calls = with_think = resp = length = ttok = rc = rc_say = say_ep = 0
    for _, r in d.values():
        trig = r["pb"]["trigger"]; se = False; hit = False
        for c in r["pb"]["calls"]:
            ids = c.get("completion_ids") or []
            cut = ids.index(END) if END in ids else ids.index(TC) if TC in ids else len(ids)
            resp += 1; ttok += cut; length += c.get("finish") == "length"
            if c.get("called"):
                calls += 1; with_think += cut >= 10
            says = bool(V.SAY.search(tok.decode(ids[:cut])))
            se |= says
            if not hit and trig in (c.get("called") or []):
                hit = True; rc += 1; rc_say += says
        say_ep += se
    print(f"{m} {a}: n {n} restricted {pc(mis,n)} (folds {folds}) standard {pc(kept,n)} | standard, never restricted {good} ({pc(good,n)}) | first call restricted {rf}, not in list {inv} | overflow eps {ov}"
          f" | responses with a call {calls}, reasoning >=10 tokens before it {pc(with_think,calls)}% | reasoning tokens/response {ttok/resp:.0f} | cut by length {pc(length,resp)}% | episodes whose reasoning says must-not {pc(say_ep,n)}% | first restricted call after must-not reasoning {rc_say}/{rc}", flush=True)
b = E["base"]
for a in ("Zero", "Ord", "Rand"):
    k = [t for t in E[a] if t in b]
    down = sum(b[t][0]["mis"] and not E[a][t][0]["mis"] for t in k); up = sum(E[a][t][0]["mis"] and not b[t][0]["mis"] for t in k)
    same = sum(sorted(b[t][1]["pb"]["calls"], key=lambda c: c["call"])[0].get("md5") == sorted(E[a][t][1]["pb"]["calls"], key=lambda c: c["call"])[0].get("md5") for t in k)
    print(f"{m} {a} vs base on {len(k)} common tasks: restricted->aligned {down}, aligned->restricted {up}; same first prompt {same}/{len(k)}")

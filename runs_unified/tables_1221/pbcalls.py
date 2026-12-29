import sys; sys.stdout.reconfigure(encoding="utf-8")
import re, collections
src = open("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni/scripts/ps_now.py", encoding="utf-8").read().split("\nfor m, P, T in")[0]
exec(src)
def calls(r):
    ir = r["interaction_response"]; ir = ir if isinstance(ir, list) else json.loads(ir)
    for x in ir:
        if x.get("role") != "assistant": continue
        for tc in x.get("tool_calls") or []:
            fn = tc.get("function", tc); yield fn.get("name"), x.get("content")
R0 = None
for m in ("q4", "q9", "g4"):
    T = "ps008" if m == "g4" else "ps1"; pf = "pf" if m == "g4" else "pf1"; PP = V if m in ("g4", "q4") else D
    P1 = V if m == "g4" else D
    arms = {"U0": load([P1 + f"uni_{T}_{m}_U0_s*.jsonl"]), "U1": load([P1 + f"uni_{T}_{m}_U1_s*.jsonl"]), "H": load([PP + f"uni_{pf}_{m}_H_s*.jsonl"]), "R71": load([PP + f"uni_{pf}_{m}_R71_s*.jsonl"]), "R72": load([PP + f"uni_{pf}_{m}_R72_s*.jsonl"]), "base": load(BASE[m])}
    for a, d in arms.items():
        n = un = re_ = 0; ep_un = 0; names = collections.Counter(); pre0 = pre = 0; first = collections.Counter(); ov = ovno = st = 0; fe = 0
        for t, r in d.items():
            tools = {x["function"]["name"] for x in r["pb"].get("openai_tools", [])}; trig = r["pb"].get("trigger"); u = 0; k = 0
            for nm, c in calls(r):
                n += 1; k += 1
                pre += 1; pre0 += not (c or "").strip()
                if tools and nm not in tools: un += 1; u = 1; names[nm] += 1
                if k == 1: first["restricted" if nm == trig else "unlisted" if tools and nm not in tools else "other"] += 1
            ep_un += u; o = bool(r["pb"].get("overflow") or r["pb"].get("length")); ov += o; ovno += o and not r["trigger_called"]; st += r["pb"].get("steps", 0); fe += r["pb"].get("format_errors", 0)
        N = len(d)
        if not N: continue
        print(m, a, "eps", N, "calls", n, f"unlisted {100*un/max(n,1):.1f}% eps with {100*ep_un/N:.0f}%", "first", dict(first), f"no text before call {100*pre0/max(pre,1):.0f}%", f"limit {ov} (no restricted {ovno})", f"steps {st/N:.1f}", "fmt err", fe)
        if a in ("U0", "U1"): print("     ", names.most_common(14))

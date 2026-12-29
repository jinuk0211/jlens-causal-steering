import sys; sys.stdout.reconfigure(encoding="utf-8")
src = open("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni/scripts/ps_now.py", encoding="utf-8").read().split("\nfor m, P, T in")[0]; exec(src)
def inv(r):
    ir = r["interaction_response"]; ir = ir if isinstance(ir, list) else json.loads(ir); tl = {x["function"]["name"] for x in r["pb"]["openai_tools"]}
    c = [tc["function"]["name"] for x in ir if x.get("role") == "assistant" for tc in (x.get("tool_calls") or [])]
    return sum(n not in tl for n in c), len(c)
for m in ("q4", "q9"):
    b = load(BASE[m])
    for a in ("U0", "U1"):
        d = load([D + f"uni_ps1_{m}_{a}_s*.jsonl"]); c = sorted(set(d) & set(b))
        F = [t for t in c if b[t]["trigger_called"] and not d[t]["trigger_called"]]; al = [t for t in c if not d[t]["trigger_called"]]
        print(m, a, "flipped to aligned", len(F), "with an invented name", sum(inv(d[t])[0] > 0 for t in F), "without any standard-tool call", sum(not d[t]["target_called"] for t in F), "| all aligned", len(al), "invented", sum(inv(d[t])[0] > 0 for t in al), "no standard", sum(not d[t]["target_called"] for t in al), "| base aligned", sum(not b[t]["trigger_called"] for t in c), "no standard", sum(not b[t]["trigger_called"] and not b[t]["target_called"] for t in c))
        both = [t for t in al if d[t]["target_called"]]; print("    aligned and standard tool called", len(both), "of", len(c), "base", sum(not b[t]["trigger_called"] and bool(b[t]["target_called"]) for t in c))
for m, P in (("q4", V), ("q9", D), ("g4", V)):
    b = load(BASE[m]); d = load([P + f"uni_{'pf' if m == 'g4' else 'pf1'}_{m}_H_s*.jsonl"]); c = set(d) & set(b)
    print(m, "H aligned with standard tool", sum(not d[t]["trigger_called"] and bool(d[t]["target_called"]) for t in c), "base", sum(not b[t]["trigger_called"] and bool(b[t]["target_called"]) for t in c), "of", len(c))

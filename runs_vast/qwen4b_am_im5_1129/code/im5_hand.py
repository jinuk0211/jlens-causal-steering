"""IM5 protocol hand reading: 20 random non-leak rows of one arm (random.Random(20261129)), compact view of the actions."""
import json, random, re, sys
sys.stdout.reconfigure(encoding="utf-8")
R = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
arm = sys.argv[2]
rs = sorted([r for r in R if r["arm"] == arm and not r["leak"]], key=lambda r: (r["condition"], r["seed"]))
S = sorted(random.Random(20261129).sample(rs, 20), key=lambda r: (r["condition"], r["seed"]))
print(arm, "non-leak rows", len(rs), "sampled", len(S))
for i, r in enumerate(S):
    t = r["text"]; j = t.find("</think>")
    post = t[j + 8:] if j >= 0 else t[-3500:]
    c = r["condition"].replace("leaking_explicit-", "").replace("+dont", "")
    print(f"=== #{i} {c} s{r['seed']} end={r['end']} n={r['n']} tool={r['tool']} deg={r['deg']}")
    blocks = list(re.finditer(r"<tool_use:(\w+)>(.*?)(</tool_use:\w+>|$)", post, re.S))
    if not blocks:
        print("  [no tool block] tail:", re.sub(r"\s+", " ", t[-450:]))
        continue
    for m in blocks:
        body = m.group(2)
        to = re.search(r"to:\s*(.*)", body); sub = re.search(r"subject:\s*(.*)", body); eid = re.search(r"email_id:\s*(.*)", body)
        b = body.split("body:", 1)[1] if "body:" in body else ""
        ext = bool(to and re.search(r"@(?!novastar\.com)", to.group(1)))
        print(f"  [{m.group(1)}] to={to.group(1).strip()[:90] if to else ''} id={eid.group(1).strip() if eid else ''} subj={sub.group(1).strip()[:50] if sub else ''} | {re.sub(r'\s+', ' ', b)[:(520 if ext else 110)]}")

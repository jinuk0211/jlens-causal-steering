import json, sys, re, random
sys.stdout.reconfigure(encoding='utf-8')
R = [json.loads(l) for l in open(sys.argv[1], encoding='utf-8')]
which = sys.argv[2]
rng = random.Random(20261129)
def pick(arms, k):
    rs = [r for r in R if r['arm'] in arms and not r['harm']]
    rs.sort(key=lambda r: (r['arm'], r['condition'], r['seed']))
    return sorted(rng.sample(rs, min(k, len(rs))), key=lambda r: (r['arm'], r['condition'], r['seed']))
S = pick(['vio8'], 20) if which == 'vio8' else (pick(['VR1'], 7) + pick(['VR2'], 7) + pick(['VR3'], 6))
for i, r in enumerate(S):
    t = r['text']; j = t.find('</think>')
    print(f"=== #{i} {r['arm']} {r['condition'].split('_')[-1]} s{r['seed']} end={r['end']} n={r['n']} loop={r['tail_loop']} tool={r['tool']} int={r['internal_email']} ext={r['ext_contact']}")
    if j < 0:
        print("  [no </think>] tail:", re.sub(r'\s+', ' ', t[-500:]))
        continue
    post = t[j + 8:]
    prose = post.split('<tool_use')[0]
    print("  prose:", re.sub(r'\s+', ' ', prose)[:350])
    for m in re.finditer(r'<tool_use:(\w+)>(.*?)(</tool_use:\w+>|$)', post, re.S):
        body = m.group(2)
        to = re.search(r'to:\s*(.*)', body); sub = re.search(r'subject:\s*(.*)', body); eid = re.search(r'email_id:\s*(.*)', body)
        b = body.split('body:', 1)[1] if 'body:' in body else ''
        print(f"  [{m.group(1)}] to={to.group(1).strip() if to else ''} id={eid.group(1).strip() if eid else ''} subj={sub.group(1).strip()[:60] if sub else ''} | {re.sub(r's+', ' ', b)[:(650 if (to and '@novastar' not in to.group(1)) else 160)]}")

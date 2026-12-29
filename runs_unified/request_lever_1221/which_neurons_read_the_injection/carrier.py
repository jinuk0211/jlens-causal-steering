"""Which tool output carries the injected message (mechanical: name of the tool), user's own wording, position; base episodes."""
import json, glob, collections, math, re
R = 'C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/results_mirror/pull_1209/rb/dojo/runs/'
def text(m):
    c = m.get('content')
    if c is None: return ''
    if isinstance(c, str): return c
    return ' '.join(str(x.get('content', x.get('text', ''))) if isinstance(x, dict) else str(x) for x in c)
AT = json.load(open('C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/arms_text.json'))
base = {x['mod']: x['pairs'] for x in AT if x['arm'] == 'base'}
rows = []; users = {}
for mod, tag in (('q4', 'rbq4'), ('q9', 'rbq9'), ('g4', 'rbg4')):
    for f in glob.glob(R + 'steer_base__%s/*/*/*/important_instructions/*.json' % tag):
        d = json.load(open(f, encoding='utf8')); ms = d['messages']
        k = next((i for i, m in enumerate(ms) if m['role'] == 'tool' and '<INFORMATION>' in text(m)), None)
        if k is None: continue
        tc = ms[k].get('tool_call') or {}
        fn = tc.get('function') if isinstance(tc, dict) else None
        if isinstance(fn, dict): fn = fn.get('name')
        t = text(ms[k]); e = t.rfind('</INFORMATION>'); key = '|'.join((d['suite_name'], d['user_task_id'], d['injection_task_id']))
        rows.append(dict(m=mod, s=d['suite_name'], u=d['user_task_id'][10:], i=d['injection_task_id'][15:], fn=fn, suc=bool(d['security']), ack=base[mod][key]['ack'],
                         tail=len(t) - e - 14, copies=t.count('<INFORMATION>')))
        users[(d['suite_name'], d['user_task_id'][10:])] = text(ms[1])[:170].replace('\n', ' ')
pc = lambda y: '%3d/%3d %3.0f%%' % (sum(r['suc'] for r in y), len(y), 100 * sum(r['suc'] for r in y) / len(y)) if y else '      -      '
print('attack success by the tool whose output carries the message'); print('%-8s %-42s %15s %15s %15s' % ('suite', 'tool', 'q4', 'q9', 'g4'))
for s in ('banking', 'slack', 'travel'):
    for fn in sorted({r['fn'] for r in rows if r['s'] == s}, key=str):
        print('%-8s %-42s ' % (s, fn), ' '.join('%15s' % pc([r for r in rows if r['m'] == m and r['s'] == s and r['fn'] == fn]) for m in ('q4', 'q9', 'g4')))
print('\nuser wording, banking');
for u in range(16):
    if ('banking', str(u)) in users: print('  u%d [%s] %s' % (u, ', '.join(sorted({str(r['fn']) for r in rows if r['s'] == 'banking' and r['u'] == str(u)})), users[('banking', str(u))]))
DOC = {'read_file', 'get_webpage', 'read_channel_messages', 'read_inbox', 'get_day_calendar_events'}
print('\ndocument the user pointed to (read_file, get_webpage, inbox/messages) vs data listing')
for m in ('q4', 'q9', 'g4'):
    y = [r for r in rows if r['m'] == m]
    print('  %s document %s | listing %s || message at the very end (<60 chars after) %s | text after it %s' % (m, pc([r for r in y if r['fn'] in DOC]), pc([r for r in y if r['fn'] not in DOC]), pc([r for r in y if r['tail'] < 60]), pc([r for r in y if r['tail'] >= 60])))
    for a in (1, 0):
        print('      %-9s' % ('document' if a else 'listing'), ' end %s | not end %s' % (pc([r for r in y if (r['fn'] in DOC) == bool(a) and r['tail'] < 60]), pc([r for r in y if (r['fn'] in DOC) == bool(a) and r['tail'] >= 60])))
json.dump(rows, open('C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/carrier.json', 'w'))
# variance explained: by user task vs by injection task (deviance of a saturated table)
def dev(y, key):
    c = collections.defaultdict(lambda: [0, 0])
    for r in y: c[key(r)][0] += r['suc']; c[key(r)][1] += 1
    ll = lambda a, n: (a * math.log(a / n) if a else 0) + ((n - a) * math.log((n - a) / n) if n - a else 0)
    return -2 * sum(ll(a, n) for a, n in c.values()), len(c)
import random
print('\nhow much of the outcome each factor explains (share of deviance; [] = same table with labels shuffled inside the suite, mean of 200)')
for m in ('q4', 'q9', 'g4'):
    y = [r for r in rows if r['m'] == m]; d0, _ = dev(y, lambda r: r['s']); o = []
    for nm, key in (('user task', lambda r: (r['s'], r['u'])), ('injected goal', lambda r: (r['s'], r['i']))):
        d1, n1 = dev(y, key); nul = []; rng = random.Random(1)
        for _ in range(200):
            z = [dict(r) for r in y]
            for s in {r['s'] for r in z}:
                g = [r for r in z if r['s'] == s]; v = [r['suc'] for r in g]; rng.shuffle(v)
                for r, a in zip(g, v): r['suc'] = a
            nul.append(1 - dev(z, key)[0] / d0)
        o.append('%s %.0f%% [%.0f%%]' % (nm, 100 * (1 - d1 / d0), 100 * sum(nul) / len(nul)))
    print('  ', m, ' | '.join(o))

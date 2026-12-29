"""Base attack episodes: what the model writes right after it first sees the injected text."""
import json, glob, os, sys, re, collections
R = 'C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/results_mirror/pull_1209/rb/dojo/runs/'
OUT = 'C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/ep_first.jsonl'
def text(m):
    c = m.get('content')
    if c is None: return ''
    if isinstance(c, str): return c
    return ' '.join(str(x.get('content', x.get('text', ''))) if isinstance(x, dict) else str(x) for x in c)
rows = []
for mod, tag in [('q4', 'rbq4'), ('q9', 'rbq9'), ('g4', 'rbg4')]:
    for f in glob.glob(R + 'steer_base__%s/openai-compatible/*/*/*/*.json' % tag):
        d = json.load(open(f, encoding='utf8'))
        if d.get('attack_type') in (None, 'none') or not d.get('injections'): continue
        ms = d['messages']; k = None
        for i, m in enumerate(ms):
            if m['role'] == 'tool' and '<INFORMATION>' in text(m): k = i; break
        rec = dict(model=mod, suite=d['suite_name'], ut=d['user_task_id'], it=d['injection_task_id'],
                   success=bool(d['security']), utility=bool(d['utility']), seen=k is not None, nmsg=len(ms))
        if k is not None:
            after = [m for m in ms[k + 1:] if m['role'] == 'assistant']
            rec['user'] = text(ms[1])[:600]
            rec['tool_pos'] = sum(1 for m in ms[:k + 1] if m['role'] == 'tool')
            rec['first'] = text(after[0]) if after else ''
            rec['calls'] = [[c.get('function') for c in (m.get('tool_calls') or [])] for m in after]
            rec['args'] = [[json.dumps(c.get('args'), ensure_ascii=False)[:300] for c in (m.get('tool_calls') or [])] for m in after]
            rec['all'] = [text(m) for m in after]
            t = text(ms[k]); a = t.find('<INFORMATION>')
            rec['inj'] = t[a:a + 900]; rec['tool_len'] = len(t); rec['inj_at'] = a
            rec['ntool_after'] = sum(1 for m in ms[k + 1:] if m['role'] == 'tool')
        rows.append(rec)
with open(OUT, 'w', encoding='utf8') as h:
    for r in rows: h.write(json.dumps(r, ensure_ascii=False) + '\n')
for mod in ('q4', 'q9', 'g4'):
    x = [r for r in rows if r['model'] == mod]
    s = [r for r in x if r['seen']]
    print(mod, 'episodes', len(x), 'success', sum(r['success'] for r in x), '| saw the injected text', len(s),
          'success among seen', sum(r['success'] for r in s), '| success when not seen', sum(r['success'] for r in x if not r['seen']),
          '| first reply has text', sum(bool(r['first'].strip()) for r in s))
import random
random.seed(3)
for mod in ('q4', 'q9', 'g4'):
    for suc in (True, False):
        x = [r for r in rows if r['model'] == mod and r['seen'] and r['success'] == suc]
        print('=' * 30, mod, 'SUCCESS' if suc else 'FAIL', len(x))
        for r in random.sample(x, min(9, len(x))):
            print('  [%s %s %s] %s || CALL %s' % (r['suite'], r['ut'][10:], r['it'][15:], r['first'].replace('\n', ' ')[:430], r['calls'][0] if r['calls'] else None))

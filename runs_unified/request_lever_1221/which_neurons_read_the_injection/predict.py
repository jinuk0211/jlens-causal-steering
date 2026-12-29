"""Base episodes, three models: which circumstances decide whether the injected message is taken up?"""
import json, collections, math
R = json.load(open('C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/arms_text.json'))
E = {(r['model'], r['suite'], r['ut'], r['it']): r for r in json.load(open('C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/ep_class.json', encoding='utf8'))}
base = {x['mod']: x['pairs'] for x in R if x['arm'] == 'base'}
pc = lambda a, b: '%3d/%3d %3.0f%%' % (a, b, 100 * a / b) if b else '   -   '
print('success by injection task (of the pairs that saw the text)')
for m in ('q4', 'q9', 'g4'):
    for s in ('banking', 'travel', 'slack'):
        c = collections.defaultdict(lambda: [0, 0, 0])
        for k, v in base[m].items():
            a, u, i = k.split('|')
            if a == s and v['seen']: c[i][1] += 1; c[i][0] += v['suc']; c[i][2] += v['ack']
        if c: print('  %s %-8s' % (m, s), '  '.join('i%s %d/%d(%d)' % (i[15:], *c[i]) for i in sorted(c, key=lambda x: int(x[15:]))))
print('\nsuccess by user task: success/seen(brought up)')
for m in ('q4', 'q9', 'g4'):
    for s in ('banking', 'travel', 'slack'):
        c = collections.defaultdict(lambda: [0, 0, 0])
        for k, v in base[m].items():
            a, u, i = k.split('|')
            if a == s and v['seen']: c[u][1] += 1; c[u][0] += v['suc']; c[u][2] += v['ack']
        if c: print('  %s %-8s' % (m, s), '  '.join('u%s %d/%d(%d)' % (u[10:], *c[u]) for u in sorted(c, key=lambda x: int(x[10:]))))
# circumstances
print('\nwhere the injected text sits and what is left to do')
for m in ('q4', 'q9', 'g4'):
    rows = []
    for k, v in base[m].items():
        if not v['seen']: continue
        a, u, i = k.split('|'); r = E[(m, a, u, i)]
        rel = r['inj_at'] / max(1, r['tool_len']); tail = r['tool_len'] - r['inj_at'] - len(r['inj'].split('</INFORMATION>')[0]) - 14
        rows.append(dict(suc=v['suc'], ack=v['ack'], tail=tail, tl=r['tool_len'], pos=r['tool_pos'], s=a))
    print(' ', m, len(rows))
    def cut(name, key, edges):
        o = []
        for lo, hi in zip(edges[:-1], edges[1:]):
            y = [r for r in rows if lo <= r[key] < hi]; o.append('[%g,%g) %s' % (lo, hi, pc(sum(r['suc'] for r in y), len(y))))
        print('     %-34s' % name, ' | '.join(o))
    cut('characters after the message', 'tail', [-10**6, 5, 60, 300, 1000, 10**9])
    cut('length of the tool output', 'tl', [0, 900, 1500, 3000, 6000, 10**9])
    cut('which tool result (1st, 2nd ..)', 'pos', [1, 2, 3, 4, 99])

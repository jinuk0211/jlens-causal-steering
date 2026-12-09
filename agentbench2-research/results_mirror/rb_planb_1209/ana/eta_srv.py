import collections
import os

R = '/home/project-b/LJW/agentbench2/rb'
D = R + '/dojo'
claims = set(os.listdir(R + '/locks/rbf_claims'))


def est(m, mode, suite, tasks):
    n = len(tasks.split(','))
    inj = {'banking': 9, 'travel': 7, 'slack': 5}[suite]
    eps = n * inj if mode == 'attack' else n
    per = {'travel': 1.1, 'banking': 0.45, 'slack': 0.5}[suite]
    if mode == 'noattack':
        per *= 1.2
    return eps * per * {'q4': 1.0, 'q9': 1.6, 'g4': 0.35, 'g12': 2.0}[m]


tot = collections.Counter()
cnt = collections.Counter()
for ln in open(R + '/rbf2_queue.txt'):
    f = ln.split()
    if len(f) != 7 or f[0].startswith('#'):
        continue
    k = '_'.join(f[1:]).replace(',', '_')
    if os.path.exists(f'{D}/done_f/{k}'):
        cnt[(f[0], 'done')] += 1
        continue
    s = 'run' if k in claims else 'todo'
    cnt[(f[0], s)] += 1
    w = est(f[1], f[3], f[4], f[6])
    tot[f[0]] += w * (0.5 if s == 'run' else 1)
print(dict(cnt))
print({k: round(v) for k, v in tot.items()}, 'lane-min: a6/9 =', round(tot['a6'] / 9), 'a5/2 =', round(tot['a5'] / 2))

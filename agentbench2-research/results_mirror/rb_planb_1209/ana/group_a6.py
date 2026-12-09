import collections
import os
import sys

R = '/home/project-b/LJW/agentbench2/rb'
D = R + '/dojo'
Q = R + '/rbf2_queue.txt'
FOLD = {"banking": {0: [0, 3, 5, 11, 12, 13], 1: [1, 2, 4, 6, 7, 8, 9, 10, 14, 15]},
        "travel": {0: [2, 4, 13, 15], 1: [0, 1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 17, 18, 19]},
        "slack": {0: [0, 1, 3, 5, 6, 7, 8, 10, 12, 14, 15, 16, 17, 18, 20], 1: [2, 4, 9, 11, 13, 19]}}
claims = set(os.listdir(R + '/locks/rbf_claims'))


def key(f):
    return '_'.join(f[1:]).replace(',', '_')


def est(m, mode, suite, tasks):
    n = len(tasks.split(','))
    inj = {'banking': 9, 'travel': 7, 'slack': 5}[suite]
    eps = n * inj if mode == 'attack' else n
    per = {'travel': 1.1, 'banking': 0.45, 'slack': 0.5}[suite]
    if mode == 'noattack':
        per *= 1.2
    return eps * per * {'q4': 1.0, 'q9': 1.6, 'g4': 0.35}[m]


G = collections.defaultdict(list)
for ln in open(Q):
    f = ln.split()
    if len(f) != 7 or f[0].startswith('#'):
        continue
    t0 = int(f[6].split(',')[0])
    fold = [k for k, v in FOLD[f[4]].items() if t0 in v][0]
    k = key(f)
    st = 'done' if os.path.exists(f'{D}/done_f/{k}') else ('run' if k in claims else 'todo')
    G[(f[1], f[4], fold)].append((f[0], st, est(f[1], f[3], f[4], f[6]), ' '.join(f)))
cand = []
for g, L in sorted(G.items()):
    types = collections.Counter(x[0] for x in L)
    sts = collections.Counter(x[1] for x in L)
    w = sum(x[2] for x in L if x[1] != 'done')
    print(g, dict(types), dict(sts), 'todo-min', round(w))
    if set(types) == {'a6'} and sts['done'] == 0 and sts['run'] == 0:
        cand.append((g, w))
print('movable a6 groups (nothing started):', [(g, round(w)) for g, w in cand])
if '--move' in sys.argv:
    pick = [tuple(x.split(':')) for x in sys.argv[sys.argv.index('--move') + 1].split('+')]
    pick = [(m, s, int(fo)) for m, s, fo in pick]
    for p in pick:
        assert p in [c[0] for c in cand], p
    import shutil
    shutil.copy2(Q, Q + '.before_a6_to_a5_2')
    out = []
    for ln in open(Q).read().split('\n'):
        f = ln.split()
        if len(f) == 7 and not f[0].startswith('#'):
            t0 = int(f[6].split(',')[0])
            fold = [k for k, v in FOLD[f[4]].items() if t0 in v][0]
            if (f[1], f[4], fold) in pick:
                k = key(f)
                assert f[0] == 'a6' and k not in claims and not os.path.exists(f'{D}/done_f/{k}'), ln
                f[0] = 'a5'
                ln = ' '.join(f)
        out.append(ln)
    open(Q + '.tmp', 'w').write('\n'.join(out))
    os.replace(Q + '.tmp', Q)
    print('moved to a5:', pick)

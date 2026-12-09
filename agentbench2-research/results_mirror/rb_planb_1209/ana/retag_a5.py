import os
import shutil
import sys

DRY = '--go' not in sys.argv
R = '/home/project-b/LJW/agentbench2/rb'
D = R + '/dojo'
Q = R + '/rbf2_queue.txt'
MV = D + '/runs_a5_moved_20261209'
F0 = {'2', '4', '13', '15'}


def key(f):
    return '_'.join(f[1:]).replace(',', '_')


lines = open(Q).read().split('\n')
claims = set(os.listdir(R + '/locks/rbf_claims'))
bundle, retag = [], []
for ln in lines:
    f = ln.split()
    if len(f) != 7 or f[0].startswith('#'):
        continue
    t, m, arm, mode, suite, sel, tasks = f
    k = key(f)
    tk = set(tasks.split(','))
    if m == 'q4' and suite == 'travel' and (sel == 'bt1' or (sel == '-' and tk <= F0)):
        bundle.append((ln, k, arm, mode, sel, tasks))
    elif t == 'a5' and not os.path.exists(f'{D}/done_f/{k}'):
        retag.append(k)
print('q4 travel fold-0 bundle lines:')
moves = []
for ln, k, arm, mode, sel, tasks in bundle:
    done = os.path.exists(f'{D}/done_f/{k}')
    cl = k in claims
    print(f'  {"done" if done else "    "} {"CLAIMED" if cl else ""} {ln}')
    if cl:
        sys.exit('a bundle line is claimed (running): abort')
    sx = '' if sel == '-' else '_' + sel
    ld = f'runs/steer_{arm}__rbq4{sx}' + ('_noattack' if mode == 'noattack' else '')
    for t in tasks.split(','):
        p = f'{D}/{ld}/openai-compatible/travel/user_task_{t}'
        if os.path.isdir(p):
            n = sum(len(fs) for _, _, fs in os.walk(p))
            moves.append((p, f'{MV}/{ld}/openai-compatible/travel/user_task_{t}', n))
for p, q, n in moves:
    print('  move', p.replace(D + '/', ''), f'({n} files)')
print('a5 lines to retag (not done):', len(retag))
if DRY:
    print('DRY RUN')
    sys.exit(0)

shutil.copy2(Q, Q + '.before_a5_to_a6')
for p, q, n in moves:
    os.makedirs(os.path.dirname(q), exist_ok=True)
    shutil.move(p, q)
for ln, k, arm, mode, sel, tasks in bundle:
    m = f'{D}/done_f/{k}'
    if os.path.exists(m):
        os.rename(m, m + '.a5_moved')
    tr = f'{R}/locks/rbf_tries/{k}'
    if os.path.exists(tr):
        os.remove(tr)
bkeys = {b[1] for b in bundle}
out = []
for ln in lines:
    f = ln.split()
    if len(f) == 7 and f[0] == 'a5' and (key(f) in bkeys or key(f) in retag):
        f[0] = 'a6'
        ln = ' '.join(f)
    out.append(ln)
tmp = Q + '.tmp'
open(tmp, 'w').write('\n'.join(out))
os.replace(tmp, Q)
print('queue a5 lines left:', sum(1 for ln in out if ln.startswith('a5 ')),
      'not done:', sum(1 for ln in out if ln.startswith('a5 ') and not os.path.exists(f'{D}/done_f/{key(ln.split())}')))

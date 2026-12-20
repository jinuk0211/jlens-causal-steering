import os
import shutil
import sys

R = '/home/project-b/LJW/agentbench2/rb'
D = R + '/dojo'
Q = R + '/rbf2_queue.txt'
B = Q + '.before_a5_to_a6'
MV = D + '/runs_a5_moved_20261209'


def key(f):
    return '_'.join(f[1:]).replace(',', '_')


old = {}
for ln in open(B).read().split('\n'):
    f = ln.split()
    if len(f) == 7 and not f[0].startswith('#'):
        old[key(f)] = f[0]
claims = set(os.listdir(R + '/locks/rbf_claims'))
cur = open(Q).read().split('\n')
back = []
for ln in cur:
    f = ln.split()
    if len(f) == 7 and f[0] == 'a6' and old.get(key(f)) == 'a5':
        back.append(key(f))
hit = [k for k in back if k in claims]
print('lines to return to a5:', len(back), 'claimed by a6 lanes:', hit)
if hit:
    sys.exit('abort: a6 lane already took a returned line')
out = []
for ln in cur:
    f = ln.split()
    if len(f) == 7 and key(f) in back:
        f[0] = 'a5'
        ln = ' '.join(f)
    out.append(ln)
tmp = Q + '.tmp'
open(tmp, 'w').write('\n'.join(out))
os.replace(tmp, Q)
n = 0
for root, dirs, files in os.walk(MV):
    if os.path.basename(root).startswith('user_task_'):
        rel = os.path.relpath(root, MV)
        dst = D + '/' + rel
        if os.path.exists(dst):
            print('exists, left in moved dir:', rel)
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(root, dst)
        n += 1
        dirs[:] = []
print('task dirs restored:', n)
m = 0
for x in os.listdir(D + '/done_f'):
    if x.endswith('.a5_moved'):
        os.rename(D + '/done_f/' + x, D + '/done_f/' + x[:-len('.a5_moved')])
        m += 1
print('done markers restored:', m)
left = sum(len(fs) for _, _, fs in os.walk(MV))
print('files left in moved dir:', left)
if left == 0:
    shutil.rmtree(MV)
print('a5 todo:', sum(1 for ln in out if ln.startswith('a5 ') and not os.path.exists(D + '/done_f/' + key(ln.split()))))
print('a6 todo:', sum(1 for ln in out if ln.startswith('a6 ') and not os.path.exists(D + '/done_f/' + key(ln.split()))))

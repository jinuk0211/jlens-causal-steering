import os
import shutil

R = '/home/project-b/LJW/agentbench2/rb'
q = R + '/rbf2_queue.txt'
shutil.copy2(q, q + '.before_q4bk_to_a5')
lines = open(q).read().split('\n')
out = []
moved = 0
blocked = []
for ln in lines:
    f = ln.split()
    if len(f) == 7 and f[0] == 'a6' and f[1] == 'q4' and f[4] == 'banking' and f[5] in ('bt1', '-'):
        k = '_'.join(f[1:]).replace(',', '_')
        if os.path.exists(R + '/dojo/done_f/' + k) or os.path.exists(R + '/locks/rbf_claims/' + k):
            blocked.append(k)
        f[0] = 'a5'
        ln = ' '.join(f)
        moved += 1
    out.append(ln)
if blocked:
    print('ABORT, started:', blocked)
else:
    tmp = q + '.tmp'
    open(tmp, 'w').write('\n'.join(out))
    os.replace(tmp, q)
    print('moved', moved)

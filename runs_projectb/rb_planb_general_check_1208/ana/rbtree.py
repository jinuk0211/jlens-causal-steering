import subprocess

R = '/home/project-b/LJW/agentbench2/rb'
out = subprocess.run(['ps', '-eo', 'pid=,ppid=,pgid=,args='], capture_output=True, text=True).stdout
procs = {}
kids = {}
for ln in out.splitlines():
    f = ln.split(None, 3)
    if len(f) < 4:
        continue
    pid, ppid, pgid, args = int(f[0]), int(f[1]), int(f[2]), f[3]
    procs[pid] = (ppid, pgid, args)
    kids.setdefault(ppid, []).append(pid)


def short(p):
    return procs[p][2].replace('/home/project-b/LJW/', '~/')[:140]


for name in ('rbf2', 'rbf2x'):
    pid = int(open(f'{R}/locks/{name}.pid').read().strip())
    print('=====', name, pid)
    for lane in sorted(kids.get(pid, [])):
        print(' lane', lane, short(lane))
        for c in sorted(kids.get(lane, [])):
            print('   ', c, 'pgid', procs[c][1], short(c))
            for g in sorted(kids.get(c, [])):
                if 'compile_worker' in procs[g][2]:
                    continue
                print('       ', g, 'pgid', procs[g][1], short(g))

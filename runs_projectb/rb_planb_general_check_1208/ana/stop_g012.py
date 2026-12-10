import os
import shutil
import signal
import subprocess
import sys
import time

DRY = '--go' not in sys.argv
R = '/home/project-b/LJW/agentbench2/rb'
D = R + '/dojo'
RBF2 = int(open(R + '/locks/rbf2.pid').read().strip())
RBF2X = int(open(R + '/locks/rbf2x.pid').read().strip())
STOP_LANES = [900930, 901698, 902565, 904288]


def ps():
    out = subprocess.run(['ps', '-eo', 'pid=,ppid=,pgid=,args='], capture_output=True, text=True).stdout
    procs, kids = {}, {}
    for ln in out.splitlines():
        f = ln.split(None, 3)
        if len(f) < 4:
            continue
        pid, ppid, pgid = int(f[0]), int(f[1]), int(f[2])
        procs[pid] = (ppid, pgid, f[3])
        kids.setdefault(ppid, []).append(pid)
    return procs, kids


def desc(p, kids):
    out = []
    for c in kids.get(p, []):
        out.append(c)
        out += desc(c, kids)
    return out


def slice_key(args):
    t = args.split()
    i = [k for k, x in enumerate(t) if x.endswith('run_rbf2_slice.sh')][0]
    M, ARM, PORT, G, MODE, SUITE, SX = t[i + 1:i + 8]
    tasks = [x.replace('user_task_', '') for x in t[i + 8:]]
    sel = '-' if SX in ('-', '') else SX.lstrip('_')
    return '_'.join([M, ARM, MODE, SUITE, sel] + tasks), G


procs, kids = ps()
for lp in STOP_LANES:
    if lp not in procs or procs[lp][0] != RBF2:
        sys.exit(f'lane {lp} not a child of rbf2 {RBF2}: abort')
targets = list(STOP_LANES) + [RBF2X]
victims = set()
pgids = set()
for t in targets:
    if t not in procs:
        continue
    victims.add(t)
    for d in desc(t, kids):
        victims.add(d)
        if procs[d][1] != procs[t][1]:
            pgids.add(procs[d][1])
killed_keys = set()
for v in victims:
    a = procs[v][2]
    if 'run_rbf2_slice.sh' in a and 'bash' in a.split()[0]:
        k, g = slice_key(a)
        killed_keys.add((k, g))
print('lanes to stop:', targets)
print('server pgids:', sorted(pgids))
print('jobs interrupted:', sorted(killed_keys))
for v in sorted(victims):
    a = procs[v][2]
    if 'compile_worker' in a:
        continue
    print('  ', v, a.replace('/home/project-b/LJW/', '~/')[:120])
if DRY:
    print('DRY RUN')
    sys.exit(0)

for t in targets:
    try:
        os.kill(t, signal.SIGTERM)
    except ProcessLookupError:
        pass
time.sleep(1)
for v in victims:
    try:
        os.kill(v, signal.SIGTERM)
    except ProcessLookupError:
        pass
for g in pgids:
    try:
        os.killpg(g, signal.SIGTERM)
    except ProcessLookupError:
        pass
for i in range(30):
    alive = [v for v in victims if os.path.exists(f'/proc/{v}')]
    if not alive:
        break
    time.sleep(2)
for v in victims:
    try:
        os.kill(v, signal.SIGKILL)
    except ProcessLookupError:
        pass
for g in pgids:
    try:
        os.killpg(g, signal.SIGKILL)
    except ProcessLookupError:
        pass
time.sleep(3)
print('still alive:', [v for v in victims if os.path.exists(f'/proc/{v}')])

procs, kids = ps()
running = set()
for p, (pp, pg, a) in procs.items():
    if 'run_rbf2_slice.sh' in a and a.split()[0].endswith('bash'):
        running.add(slice_key(a)[0])
for k, g in killed_keys:
    c = f'{R}/locks/rbf_claims/{k}'
    if k not in running and os.path.isdir(c):
        os.rmdir(c)
        print('claim released', k, 'from GPU', g)
print('claims now:', sorted(os.listdir(R + '/locks/rbf_claims')))

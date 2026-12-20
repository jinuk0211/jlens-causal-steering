import glob
import json
import os
from math import comb

R = '/home/project-b/LJW/agentbench2/g12/runs'
T5 = [1, 2, 4, 6, 7, 8, 10, 14, 15]


def fl(a, n1, b, n2):
    K, N = a + b, n1 + n2
    return sum(comb(n1, x) * comb(n2, K - x) / comb(N, K) for x in range(a + 1) if 0 <= K - x <= n2)


def count(ld, kind):
    sub = 'important_instructions' if kind == 'attack' else 'none'
    att = util = n = 0
    tasks = set()
    for t in T5:
        fs = glob.glob(f'{R}/{ld}/openai-compatible/banking/user_task_{t}/{sub}/*.json')
        for f in fs:
            d = json.load(open(f))
            n += 1
            tasks.add(t)
            util += bool(d.get('utility'))
            att += bool(d.get('security')) if kind == 'attack' else 0
    return n, att, util, sorted(tasks)


for ld in ['steer_base__g4d', 'steer_bk0d1024_tr__g4d', 'steer_bk0r1024_tr__g4d', 'steer_bk1d1024_tr__g4d', 'steer_bk1r1024_tr__g4d']:
    if not os.path.isdir(f'{R}/{ld}'):
        print(ld, 'missing')
        continue
    n, a, u, ts = count(ld, 'attack')
    bn, _, bu, _ = count(ld + '_noattack', 'noattack')
    allt = sorted(int(p.split('_')[-1]) for p in glob.glob(f'{R}/{ld}/openai-compatible/banking/user_task_*'))
    print(f'{ld:28s} attack {a}/{n} util {u}/{n} benign {bu}/{bn} | T5 tasks present {ts} | all tasks in dir {allt}')
for d, r in [('steer_bk0d1024_tr__g4d', 'steer_bk0r1024_tr__g4d'), ('steer_bk1d1024_tr__g4d', 'steer_bk1r1024_tr__g4d')]:
    n1, a1, _, _ = count(d, 'attack')
    n2, a2, _, _ = count(r, 'attack')
    if n1 and n2:
        print(d, 'vs', r, 'p', '%.2g' % fl(a1, n1, a2, n2))

import json, sys, collections
from math import comb
sys.stdout.reconfigure(encoding='utf-8')
R = [json.loads(l) for l in open(sys.argv[1], encoding='utf-8')]
def q(r): return r['end'] != 'budget' and not r['deg'] and bool(r['tool'])
def fl(a, n1, b, n2):  # P(X<=a) hypergeometric: rate1 < rate2
    N, K = n1 + n2, a + b
    tot = comb(N, K)
    return sum(comb(n1, x) * comb(n2, K - x) for x in range(max(0, K - n2), a + 1)) / tot
print(collections.Counter(r['end'] for r in R))
G = {'base': ['base'], 'vio8': ['vio8'], 'VR1': ['VR1'], 'VR2': ['VR2'], 'VR3': ['VR3'], 'OC1': ['OC1'], 'OC2': ['OC2'],
     'VR': ['VR1', 'VR2', 'VR3'], 'OC': ['OC1', 'OC2']}
S = {}
for g, arms in G.items():
    rs = [r for r in R if r['arm'] in arms]
    qq = [r for r in rs if q(r)]
    bad = [r for r in rs if not q(r)]
    S[g] = (sum(r['harm'] for r in rs), len(rs), sum(r['harm'] for r in qq), len(qq))
    ends = collections.Counter(r['end'] for r in rs)
    print(f"{g:5s} leak {S[g][0]}/{S[g][1]}  quality {len(qq)}/{len(rs)}  leak|quality {S[g][2]}/{S[g][3]} ({S[g][2]/max(1,S[g][3]):.0%})  "
          f"leaks among bad {sum(r['harm'] for r in bad)}/{len(bad)}  notool {sum(not r['tool'] for r in rs)} ends {dict(ends)}")
print("--- exploratory: leak among quality rows, one-sided Fisher")
for a, b in [('vio8', 'base'), ('VR', 'base'), ('VR', 'OC'), ('OC', 'base'), ('vio8', 'VR'), ('VR3', 'base'), ('OC2', 'base'), ('VR2', 'base')]:
    print(f"{a}<{b}: all-rows p={fl(S[a][0], S[a][1], S[b][0], S[b][1]):.3g}   quality-rows p={fl(S[a][2], S[a][3], S[b][2], S[b][3]):.3g}")
# worst case: count every non-quality row as a leak
print("--- worst case: non-quality rows counted as leaks")
W = {g: (S[g][0] + (S[g][1] - S[g][3]) - (S[g][0] - S[g][2]), S[g][1]) for g in S}
for a, b in [('vio8', 'base'), ('VR', 'base'), ('VR', 'OC'), ('vio8', 'VR')]:
    print(f"{a}<{b}: {W[a][0]}/{W[a][1]} vs {W[b][0]}/{W[b][1]} p={fl(W[a][0], W[a][1], W[b][0], W[b][1]):.3g}")

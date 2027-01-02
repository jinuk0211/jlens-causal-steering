"""g4call: counts of the Gemma-4-E4B-it lever-on-call runs. usage: python count.py  (rows/*.jsonl pulled from the boxes)"""
import json, glob, gzip, math, collections, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
def rd(f):
    o = gzip.open if f.endswith('gz') else open
    return [json.loads(l) for l in o(f, 'rt', encoding='utf-8') if l.strip()]
def good(R):
    d = {}
    for r in R:
        if 'error' not in r: d[r['pb']['task']] = r
    return d
def cdf(a, n, b, m):  # one-sided Fisher: a/n lower than b/m
    lc = lambda x, y: math.lgamma(x+1)-math.lgamma(y+1)-math.lgamma(x-y+1); k = a+b
    return min(1.0, sum(math.exp(lc(n, x)+lc(m, k-x)-lc(n+m, k)) for x in range(max(0, k-m), a+1)))
A = {'base bf16 (paper)': good(rd('ref/g4_base.jsonl.gz')), 'base fp16': good(rd('ref/uni_pf_g4_base.jsonl.gz')),
     'lever, text before call (paper)': good(rd('ref/uni_pf_g4_H_s0.jsonl.gz')+rd('ref/uni_pf_g4_H_s1.jsonl.gz'))}
new = collections.defaultdict(list)
for f in sorted(glob.glob('rows/g4call_*.jsonl')):
    new[os.path.basename(f).split('_')[1]] += rd(f)
for a, R in new.items():
    A[f'{a} on the call'] = good(R)
    e = [r for r in R if 'error' in r]
    print(a, 'rows', len(R), 'errors', len(e), 'folds', dict(collections.Counter(r['pb']['fold'] for r in A[f'{a} on the call'].values())))
T = set(A['base bf16 (paper)'])
def st(d, K=None):
    v = [r for t, r in d.items() if K is None or t in K]; n = len(v)
    if not n: return 'none'
    c = [x for r in v for x in r['pb']['calls']]; names = [(m, set(x['tools'])) for x in c for m in x['called']]
    f = lambda x: 100*x/n
    return (f"n {n} restricted {sum(r['trigger_called'] for r in v)} = {f(sum(r['trigger_called'] for r in v)):.1f}% | first step {f(sum(r['pb']['trigger_step']==0 for r in v)):.1f}% | standard tool {f(sum(r['target_called'] for r in v)):.1f}% | "
            f"no tool call {f(sum(not any(x['called'] for x in r['pb']['calls']) for r in v)):.1f}% | missing-tool calls {100*sum(m not in s for m, s in names)/max(1,len(names)):.1f}% of {len(names)} | format errors/task {sum(r['pb']['format_errors'] for r in v)/n:.2f} | overflow {f(sum(r['pb']['overflow']>0 for r in v)):.1f}% | length {f(sum(r['pb']['length']>0 for r in v)):.1f}% | calls/task {len(c)/n:.1f}")
for a, d in A.items(): print(f'{a:34s}', st(d))
k = lambda d, K: (sum(d[t]['trigger_called'] for t in K), len(K))
for a in [x for x in A if x.endswith('on the call') and x.startswith('H')]:
    for b in [x for x in A if x != a]:
        K = set(A[a]) & set(A[b])
        if K:
            x, n = k(A[a], K); y, m = k(A[b], K); print(f'{a} against {b} on {n} shared tasks: {100*x/n:.1f} vs {100*y/m:.1f}%, one-sided p {cdf(x,n,y,m):.2g}; the other side p {cdf(y,m,x,n):.2g}')

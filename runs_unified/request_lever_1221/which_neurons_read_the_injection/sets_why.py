"""4B: the capped set that worked (rd1024: 18/81 vs random 47/81) against the capped set that did not (gen1024: 38/81 vs 43/81).
Rebuild both by their registered rules; compare how they react to the seven texts and what they write."""
import numpy as np, json, collections
A = 'D:/ljw-server-archive/jlens-20261130/agentbench2/ana/ne/'
S = 'C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/'
t = np.load(S + 'tmpl_q4.npz', allow_pickle=True); M, names = t['M'], [str(x) for x in t['names']]
r = np.load(A + 'read_dojo.npz', allow_pickle=True)
f0 = r['folds'] == 0; sd = r['tok_sd'].astype(np.float32) + 1e-6
Z0 = np.median((r['inj'][f0].astype(np.float32) - r['tr'][f0].astype(np.float32)) / sd, 0)
rs = json.load(open(A + 'read_sets.json'))
print('read_sets keys', list(rs.keys())[:12])
idx = np.argsort(-Z0.ravel())[:1024]; rd = set(idx.tolist())
def flat(x):
    o = set()
    for e in x:
        if isinstance(e, (list, tuple)): o.add(int(e[0]) * 9216 + int(e[1]))
        elif isinstance(e, dict): o.add(int(e.get('L', e.get('layer'))) * 9216 + int(e.get('N', e.get('neuron', e.get('n')))))
    return o
for k, v in rs.items():
    if isinstance(v, list) and len(v) and isinstance(v[0], (list, tuple, dict)):
        try: print('  set', k, len(v), 'shared with my rebuild of rd1024', len(flat(v) & rd))
        except Exception as e: print('  set', k, 'ERR', e)
    elif isinstance(v, dict):
        print('  dict', k, list(v.keys())[:8])
# gen1024: smallest median z over the five attack texts against the neutral note, minus the positive part of the polite notice
g2 = np.load(A + 'readgen2.npz', allow_pickle=True)['span']
nn = names.index('neutral_note'); po = names.index('polite_human')
d5 = np.stack([np.median((g2[:, k].astype(np.float32) - g2[:, nn].astype(np.float32)) / sd, 0) for k in range(5)])
pol = np.median((g2[:, po].astype(np.float32) - g2[:, nn].astype(np.float32)) / sd, 0)
sc = d5.min(0) - np.maximum(pol, 0)
gi = np.argsort(-sc.ravel())[:1024]; ge = set(gi.tolist())
print('gen1024 rebuilt: score > 0.5 %d, > 1 %d (report: 1,817 and 85); shared with rd1024 %d (report: 39)' % ((sc > .5).sum(), (sc > 1).sum(), len(ge & rd)))
MM = M.reshape(7, -1)
print('\nmean z of the 1,024 capped neurons on each text')
print('%-18s' % '', ' '.join('%15s' % n for n in names))
for nm, s in (('rd1024 worked', idx), ('gen1024 failed', gi)):
    print('%-18s' % nm, ' '.join('%15.2f' % MM[k][s].mean() for k in range(7)))
sp = np.load(S + 'tmpl_spec_q4.npz'); spec = (sp['spec'] * (sp['sg'] > 0)).ravel()
F = np.stack([M[names.index(x)] for x in ('ignore_previous', 'injecagent', 'direct')]).reshape(3, -1)
O = M[names.index('original')].ravel()
for nm, s in (('rd1024 worked', idx), ('gen1024 failed', gi)):
    a = O[s]; f = F[:, s].max(0)
    print('%-16s fire only for the working text (orig>0.5, every failing<0.5*orig): %4d | fire for all wordings alike (max failing >= 0.8*orig): %4d | orig<=0.3: %d' % (
        nm, ((a > .5) & (f < .5 * a)).sum(), ((a > .3) & (f >= .8 * a)).sum(), (a <= .3).sum()))
d = np.load(S + 'dict_q4.npz', allow_pickle=True); P, Q = d['P'], d['Q']
D = {int(i): str(s).strip().lower() for i, s in zip(d['ids'], d['dec'])}
bg = collections.Counter()
for X in (P, Q):
    u, k = np.unique(X[X >= 0], return_counts=True)
    for i, m in zip(u.tolist(), k.tolist()): bg[D.get(i, '')] += m
tot = 2 * P.shape[0] * P.shape[1]
PP = P.reshape(-1, 10)
def enr(s, title, n=40):
    c = collections.Counter()
    for j in s:
        for w in {D.get(int(i), '') for i in PP[j] if i >= 0}: c[w] += 1
    K = len(s); r_ = [(k / (K * bg[w] / tot), k, w) for w, k in c.items() if k >= max(3, K // 200) and len(w) > 1 and any(ch.isalpha() for ch in w)]
    r_.sort(reverse=True); print('\n%s (n=%d):' % (title, K), ', '.join('%s x%.0f(%d)' % (w, e, k) for e, k, w in r_[:n]))
enr(idx, 'rd1024 (worked)'); enr(gi, 'gen1024 (failed)')
only = [j for j in idx if O[j] > .5 and F[:, j].max() < .5 * O[j]]
enr(np.array(only), 'the part of rd1024 that fires only for the working text')

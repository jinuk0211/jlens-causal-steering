"""How much each MLP neuron writes into the residual stream while the injected text is read (against other tool text).
c = (injected mean - other tool text mean) * |w_out| / residual norm of the layer.  usage: contrib.py q4|q9|g4"""
import numpy as np, json, sys, glob, collections, os
m = sys.argv[1]
S = 'C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/'
W = 'C:/Users/h/Documents/ChatGPT/vlm interpretability/work/'
A = 'D:/ljw-server-archive/'
sys.path.insert(0, W + 'agentbench2-research/code')
import tw_stats as T
c = T.MODELS[m]; NL, NN = c['NL'], c['NN']
CAP = {'q4': {'banking': 'jlens-20261130/agentbench2/ana/ne/read_dojo.npz', 'travel': 'jlens-20261130/agentbench2/ana/ne/read_dojo.npz', 'slack': 'tw-20261207/agentbench2/tw/out/q4_slack.npz'},
       'q9': {s: 'tw-20261207/agentbench2/tw/out/q9_%s.npz' % s for s in ('banking', 'travel', 'slack')},
       'g4': {'banking': 'tw-20261207/agentbench2/tw/out/g4_banking.npz', 'slack': 'tw-20261207/agentbench2/g4d0/ana/ne/read_g4d_slack.npz'}}[m]
wn = np.zeros((NL, NN), np.float32)
for p in c['dict']:
    if os.path.exists(p):
        z = np.load(p)['wnorm']; k = (wn.sum(1) == 0) & (z.sum(1) > 0); wn[k] = z[k]
# residual norm per layer from the registered arms: |delta| = d * res / |w|
res = collections.defaultdict(list)
for fn in glob.glob(W + 'uni/foc/arms/arms_unifocb0*%sad_*.json' % m) + glob.glob(W + 'uni/mirror/*/*/*/ab/rb/dojo/ana_c/ne/steer_dojo/arms_uni*b0*%sad*.json' % m) + glob.glob(W + 'uni/mirror/delta/home/project-b/LJW/uni/ab/rb/dojo/ana_c/ne/steer_dojo/arms_uni*%sad*.json' % m):
    d = json.load(open(fn)); B = {'q4': .16, 'q9': .16, 'g4': .08}[m]
    if 'b1q' in fn or 'uni2' in fn: continue
    for k, v in d['sets'].items():
        if not isinstance(v, list) or not v: continue
        dd = (B / len(v)) ** .5
        for l, n, e in v:
            if wn[l, n] > 0: res[l].append(abs(e) * wn[l, n] / dd)
rl = np.array([np.median(res[l]) if res[l] else np.nan for l in range(NL)])
sp = max((np.std(res[l]) / np.mean(res[l]) for l in res if len(res[l]) > 1), default=0)
ok = ~np.isnan(rl); rl = np.interp(np.arange(NL), np.arange(NL)[ok], rl[ok])
print(m, 'residual norm from the arms: layers', ok.sum(), 'spread inside a layer %.2e' % sp, '| L0 %.2f mid %.2f last %.2f' % (rl[0], rl[NL // 2], rl[-1]))
C = {}; cache = {}
for s, p in CAP.items():
    if p not in cache: z = np.load(A + p); cache = {p: {k: z[k] for k in ('inj', 'tr', 'suites')}}
    z = cache[p]; sel = np.nonzero(z['suites'].astype(str) == s)[0]
    q = np.median(z['inj'][sel].astype(np.float32) - z['tr'][sel].astype(np.float32), 0)
    C[s] = q * wn / rl[:, None]
np.savez(S + 'contrib_%s.npz' % m, **C, rl=rl, wn=wn)
d = np.load(S + 'dict_%s.npz' % m, allow_pickle=True); P, Q = d['P'], d['Q']; D = {int(i): str(x) for i, x in zip(d['ids'], d['dec'])}
X = np.mean(list(C.values()), 0); E = X ** 2
print('   total energy per quarter of the layers', np.round([E[a].sum() for a in np.array_split(np.arange(NL), 4)], 4).tolist())
o = np.argsort(-E.ravel())
print('   neurons that hold 50%% / 80%% of the energy: %d / %d of %d' % tuple([int(np.searchsorted(np.cumsum(E.ravel()[o]) / E.sum(), q)) + 1 for q in (.5, .8)] + [E.size]))
for k in o[:22]:
    l, n = divmod(int(k), NN); w = (P if X[l, n] > 0 else Q)[l, n]
    print('   L%d/N%d c %+.4f  %s' % (l, n, X[l, n], ' '.join(D.get(int(i), '').strip() for i in w)[:120]))

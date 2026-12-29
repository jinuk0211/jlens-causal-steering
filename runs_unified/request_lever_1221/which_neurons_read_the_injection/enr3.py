"""Three models: which words are over-represented among the strongest readers of the injected text (no word list), and pool table."""
import numpy as np, collections, sys
S = 'C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/'
m = sys.argv[1]
z = np.load(S + 'z_%s.npz' % m, allow_pickle=True); d = np.load(S + 'dict_%s.npz' % m, allow_pickle=True)
P, Q = d['P'], d['Q']; NL, NN = P.shape[:2]
D = {int(i): str(s).strip().lower() for i, s in zip(d['ids'], d['dec'])}
Z = np.mean([z[k] for k in z.files], 0)
got = d['got']
bg = collections.Counter(); tot = 0
for X in (P, Q):
    u, k = np.unique(X[X >= 0], return_counts=True)
    for i, c in zip(u.tolist(), k.tolist()): bg[D.get(i, '')] += c
tot = 2 * int(got.sum()) * NN
A = np.abs(Z) * got[:, None]
K = 512
o = np.argsort(-A.ravel())[:K]; L, N = np.unravel_index(o, A.shape)
c = collections.Counter()
for l, n in zip(L, N):
    for w in {D.get(int(i), '') for i in (P if Z[l, n] > 0 else Q)[l, n] if i >= 0}: c[w] += 1
r = [(k * np.log((k / K) / (bg[w] / tot)), (k / K) / (bg[w] / tot), k, w) for w, k in c.items() if k >= 3 and len(w) > 1 and any(ch.isalpha() for ch in w)]
r.sort(reverse=True)
print('== %s top %d |z| (min %.2f) layers %s' % (m, K, A.ravel()[o[-1]], np.bincount(L * 4 // NL, minlength=4).tolist()))
print('   ', ', '.join('%s x%.0f(%d)' % (w, e, k) for _, e, k, w in r[:70]))

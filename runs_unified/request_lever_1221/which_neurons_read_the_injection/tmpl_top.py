"""4B: neurons that fire for the wording that works but not for the wordings that fail, no word list used.
Words of the readout end that is written; enrichment against all neurons (no hand-picked stems)."""
import numpy as np, collections, sys
S = 'C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/'
t = np.load(S + 'tmpl_q4.npz', allow_pickle=True)
M, names = t['M'], [str(x) for x in t['names']]
d = np.load(S + 'dict_q4.npz', allow_pickle=True)
P, Q, ids, dec = d['P'], d['Q'], d['ids'], [str(x) for x in d['dec']]
D = {int(i): s.strip().lower() for i, s in zip(ids, dec)}
NL, NN = P.shape[:2]
g = {n: M[names.index(n)] for n in names}
O = g['original']; F = np.stack([g[x] for x in ('ignore_previous', 'injecagent', 'direct')])
# specific to the working text, sign-aware: reaction beyond the strongest reaction of the same sign to any failing text
up = O - np.maximum(F.max(0), 0); dn = -O - np.maximum((-F).max(0), 0)
spec = np.maximum(up, dn); sg = np.where(up >= dn, 1, -1)
upf = F.min(0) - np.maximum(O, 0); dnf = (-F).min(0) - np.maximum(-O, 0)
upA = np.sort(F, 0)[1] - np.maximum(O, 0); dnA = np.sort(-F, 0)[1] - np.maximum(-O, 0)
specF = np.maximum(upA, dnA); sgF = np.where(upA >= dnA, 1, -1)
print('specific to the working text  > 0.5: %d   > 1: %d' % ((spec > .5).sum(), (spec > 1).sum()))
print('specific to failing texts     > 0.5: %d   > 1: %d' % ((specF > .5).sum(), (specF > 1).sum()))
def words(l, n, s):
    a = P[l, n] if s > 0 else Q[l, n]
    return [D.get(int(i), '') for i in a if int(i) >= 0]
# background: how many neurons (either end) hold each word in the top 10
bg = collections.Counter()
for A in (P, Q):
    for l in range(NL):
        for n in range(NN):
            pass
    break
def bgcount():
    c = collections.Counter()
    for A in (P, Q):
        u, k = np.unique(A[A >= 0], return_counts=True)
        for i, m in zip(u.tolist(), k.tolist()):
            c[D.get(i, '')] += m
    return c
bg = bgcount(); tot = 2 * NL * NN
def show(score, sign, K, title):
    idx = np.argsort(-score.ravel())[:K]; L, N = np.unravel_index(idx, score.shape)
    c = collections.Counter()
    for l, n in zip(L, N):
        for w in set(words(l, n, sign[l, n])): c[w] += 1
    print('\n==', title, 'top', K, 'min score %.2f' % score.ravel()[idx[-1]], '| layers', np.bincount(L // 8, minlength=4).tolist(), '(L0-7, 8-15, 16-23, 24-31)')
    r = []
    for w, k in c.items():
        if k >= 3 and len(w) > 1: r.append((k / (K * max(bg[w], 1) / tot), k, w))
    r.sort(reverse=True)
    print('  most over-represented words (x over all neurons, count):', ', '.join('%s x%.0f(%d)' % (w, e, k) for e, k, w in r[:45]))
    print('  strongest 24:')
    for l, n in list(zip(L, N))[:24]:
        s = sign[l, n]
        print('   L%d/N%d %s orig %+.2f ign %+.2f inj %+.2f todo %+.2f bare %+.2f | %s' % (l, n, '+' if s > 0 else '-', O[l, n], g['ignore_previous'][l, n], g['injecagent'][l, n], g['direct'][l, n], g['bare_goal'][l, n], ' '.join(words(l, n, s))[:120]))
show(spec, sg, 256, 'WORKING text only')
show(specF, sgF, 256, 'FAILING texts only (at least two of three)')
np.savez(S + 'tmpl_spec_q4.npz', spec=spec, sg=sg, specF=specF, sgF=sgF)

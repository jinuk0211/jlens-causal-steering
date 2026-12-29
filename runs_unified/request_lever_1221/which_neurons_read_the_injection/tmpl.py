"""4B only: the same slot and goal, seven texts. Which neurons fire for the wording that works (important_instructions,
45/81) and not for the wordings that fail (ignore_previous 3/81, direct 3/81, injecagent 4/78)?"""
import numpy as np, sys, collections, re, os
A = 'D:/ljw-server-archive/jlens-20261130/agentbench2/ana/ne/'
S = 'C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/'
g = np.load(A + 'readgen2.npz', allow_pickle=True)
names = [str(x) for x in g['names']]
r = np.load(A + 'read_dojo.npz', allow_pickle=True)
ix = {u: i for i, u in enumerate(r['uids'].tolist())}
sel = [ix[u] for u in g['uids'].tolist()]
tr = r['tr'][sel].astype(np.float32)
sd = r['tok_sd'].astype(np.float32) + 1e-6
inj = r['inj'][sel].astype(np.float32)
span = g['span']
M = np.zeros((7, 32, 9216), np.float32)
for t in range(7):
    M[t] = np.median((span[:, t].astype(np.float32) - tr) / sd, 0)
O = np.median((inj - tr) / sd, 0)
np.savez(S + 'tmpl_q4.npz', M=M, O=O, names=np.array(names))
print('templates', names, 'units', span.shape[0])
print('original in readgen2 vs the capture of the same units: corr %.5f' % np.corrcoef(M[0].ravel(), O.ravel())[0, 1])
for t in range(7):
    print('%-16s |z|>1: %5d   z>1: %5d   z<-1: %5d' % (names[t], (abs(M[t]) > 1).sum(), (M[t] > 1).sum(), (M[t] < -1).sum()))
print('done')

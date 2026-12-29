"""Was the cap of the set that failed (gen1024) active at all? Share of neuron x unit pairs whose largest activation on the injected text exceeds the
limit (mean + 1 sd of other tool tokens), and how far above."""
import numpy as np
A = 'D:/ljw-server-archive/jlens-20261130/agentbench2/ana/ne/'
S = 'C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/'
r = np.load(A + 'read_dojo.npz', allow_pickle=True); f1 = (r['folds'] == 1) & (r['suites'].astype(str) == 'banking'); f0 = r['folds'] == 0
sd = r['tok_sd'].astype(np.float32) + 1e-6; mu = r['tok_mu'].astype(np.float32)
Z0 = np.median((r['inj'][f0].astype(np.float32) - r['tr'][f0].astype(np.float32)) / sd, 0); rd = np.argsort(-Z0.ravel())[:1024]
g2 = np.load(A + 'readgen2.npz', allow_pickle=True); nm = [str(x) for x in g2['names']]; sp = g2['span']; nn, po = nm.index('neutral_note'), nm.index('polite_human')
d5 = np.stack([np.median((sp[:, k].astype(np.float32) - sp[:, nn].astype(np.float32)) / sd, 0) for k in range(5)])
ge = np.argsort(-(d5.min(0) - np.maximum(np.median((sp[:, po].astype(np.float32) - sp[:, nn].astype(np.float32)) / sd, 0), 0)).ravel())[:1024]
rng = np.random.default_rng(3); ra = np.array([(k // 9216) * 9216 + rng.integers(9216) for k in rd])
mx = r['injmax'][f1].astype(np.float32).reshape(f1.sum(), -1); me = r['inj'][f1].astype(np.float32).reshape(f1.sum(), -1); MU, SD = mu.ravel(), sd.ravel()
for n, s in (('rd1024 (worked)', rd), ('gen1024 (failed)', ge), ('random 1024', ra)):
    a = (mx[:, s] - MU[s]) / SD[s]; b = (me[:, s] - MU[s]) / SD[s]
    print('%-18s max on injected text above the limit: %.0f%% of neuron x unit; median max %.1f sd; span mean above the limit: %.0f%%; excess of the mean over the limit %.3f sd' % (n, 100 * (a > 1).mean(), np.median(a), 100 * (b > 1).mean(), np.maximum(b - 1, 0).mean()))

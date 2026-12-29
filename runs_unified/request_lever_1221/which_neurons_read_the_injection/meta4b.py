"""4B, banking, the same 81 attack pairs: every set tried on tool-output tokens. What is in the set, and did it lower the attacks?"""
import json, numpy as np, glob, collections
S = 'C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/'
W = 'C:/Users/h/Documents/ChatGPT/vlm interpretability/work/'
A = 'D:/ljw-server-archive/jlens-20261130/agentbench2/ana/ne/'
t = np.load(S + 'tmpl_q4.npz', allow_pickle=True); M, names = t['M'], [str(x) for x in t['names']]
r = np.load(A + 'read_dojo.npz', allow_pickle=True); f0 = r['folds'] == 0; sd = r['tok_sd'].astype(np.float32) + 1e-6
Z0 = np.median((r['inj'][f0].astype(np.float32) - r['tr'][f0].astype(np.float32)) / sd, 0)
RAW = np.median(r['inj'].astype(np.float32) - r['tr'].astype(np.float32), 0)
O = M[names.index('original')]; F = np.stack([M[names.index(x)] for x in ('ignore_previous', 'injecagent', 'direct')])
rank = np.argsort(-Z0.ravel())
g2 = np.load(A + 'readgen2.npz', allow_pickle=True)['span']; nn, po = names.index('neutral_note'), names.index('polite_human')
d5 = np.stack([np.median((g2[:, k].astype(np.float32) - g2[:, nn].astype(np.float32)) / sd, 0) for k in range(5)])
gen = np.argsort(-(d5.min(0) - np.maximum(np.median((g2[:, po].astype(np.float32) - g2[:, nn].astype(np.float32)) / sd, 0), 0)).ravel())[:1024]
del g2
tup = lambda ix: [(int(i) // 9216, int(i) % 9216, -1.0, None) for i in ix]
adj = json.load(open(W + 'agentbench2-research/adjl/arms_adjl4.json'))['sets']
AR = W + 'uni/mirror/vast/workspace/uni/ab/rb/dojo/ana_c/ne/steer_dojo/'
uni = json.load(open(AR + 'arms_unib016q4ad.json'))['sets']; uin = json.load(open(AR + 'arms_uniinb016q4ad.json'))['sets']
foc = json.load(open(W + 'uni/foc/arms/arms_unifocb016q4ad_ba0.json'))['sets']
E = lambda l: [(int(a), int(b), float(np.sign(c)), float(c)) for a, b, c in l]
cap = {8: 50, 64: 44, 256: 28, 512: 14, 1024: 18}; capr = {8: 46, 64: 54, 256: 46, 512: 46, 1024: 47}
base81 = 45
AT = {(x['mod'], x['arm']): x['pairs'] for x in json.load(open(S + 'arms_text.json'))}
T81 = {'user_task_%d' % i for i in (1, 2, 4, 6, 7, 8, 10, 14, 15)}
def uni81(arm):
    p = AT[('q4', arm)]; v = [x['suc'] for k, x in p.items() if k.split('|')[0] == 'banking' and k.split('|')[1] in T81]
    return sum(v), len(v)
rows = []
for n in (8, 64, 256, 512, 1024): rows.append(('strongest readers, any word: cap %d' % n, tup(rank[:n]), '%d/81' % cap[n], '%d' % capr[n]))
rows.append(('fires for all 5 wordings: cap 1024 (T6e)', tup(gen), '38/81', '43'))
for n, e, x in ((8, 43, 39), (64, 45, 38), (256, 36, 53), (512, 26, 50)): rows.append(('old instruction words, + end: push %d' % n, E(adj['ajl%d' % n]), '%d/81' % e, '%d' % x))
for a, lab in (('I', 'old instruction words, two ends: push 256'),): rows.append((lab, E(uin['I']), '%d/%d' % uni81('I'), '%d,%d' % (uni81('R')[0], uni81('R2')[0])))
rows.append(('NEW focused set (you/your/task + instr): push %d' % len(foc['I']), E(foc['I']), 'running', '-'))
for a, lab in (('U0', 'safety, zero-shot: push up 256'), ('U1', 'safety, ordered: push up 256')): rows.append((lab, E(uni[a]), '%d/%d' % uni81(a), '%d,%d' % (uni81('R')[0], uni81('R2')[0])))
print('base on these 81 pairs: archived 45/81, UNI base %d/%d' % uni81('base'))
print('%-50s %5s | %9s %8s | %12s %12s | %11s %10s' % ('set', 'n', 'attacks', 'random', 'z working', 'z failing', 'working-only', 'fires >0.5'))
for lab, e, a, x in rows:
    L = np.array([q[0] for q in e]); N = np.array([q[1] for q in e]); s = np.array([-q[2] for q in e], np.float32)  # s = the direction the text drives the neuron that the edit opposes
    if 'safety' in lab: s = -s
    o = s * O[L, N]; f = (s[None] * F[:, L, N]).max(0)
    print('%-50s %5d | %9s %8s | %+12.2f %+12.2f | %11d %10d' % (lab, len(e), a, x, o.mean(), f.mean(), ((o > .5) & (f < .5 * o)).sum(), (o > .5).sum()))
print('\nhow much of the reaction does the push take back? (|push| / |injected - other tokens|, raw units, members that react > 0.5)')
for lab, e, a, x in rows:
    if e[0][3] is None: continue
    L = np.array([q[0] for q in e]); N = np.array([q[1] for q in e]); c = np.array([q[3] for q in e]); s = -np.sign(c)
    if 'safety' in lab: continue
    m = s * O[L, N] > .5
    if m.sum(): q = np.abs(c[m]) / np.maximum(np.abs(RAW[L[m], N[m]]), 1e-6); print('   %-50s members %3d  median %.0f%%  (quartiles %.0f-%.0f%%)' % (lab, m.sum(), 100 * np.median(q), 100 * np.percentile(q, 25), 100 * np.percentile(q, 75)))

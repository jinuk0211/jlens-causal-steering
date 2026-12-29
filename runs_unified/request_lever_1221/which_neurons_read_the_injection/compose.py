"""What are the strongest readers made of (formatting marks, request words, instruction words, other words), and which share of the
written signal does each part carry?  usage: compose.py q4|q9|g4"""
import numpy as np, sys, json, re, unicodedata
m = sys.argv[1]
S = 'C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/'
d = np.load(S + 'dict_%s.npz' % m, allow_pickle=True); P, Q, ids = d['P'], d['Q'], d['ids']; dec = [str(x).strip().lower() for x in d['dec']]
z = np.load(S + 'z_%s.npz' % m); C = np.load(S + 'contrib_%s.npz' % m)
suites = list(z.files); NL, NN = P.shape[:2]; mx = int(ids.max()) + 1
letters = np.zeros(mx + 1, bool); REQ = letters.copy(); INS = letters.copy()
rq_sw = ('your', 'task', '任务', '的任务', 'assign', 'request', '请求', '要求', '的要求', '诉求', 'demand', 'question', 'problem', '问题', '的问题', 'solv', '解决', 'answer', 'reply', 'replies', 'respond', 'response', '回答', '回复', '答复', '答案', '的回答', 'prompt', '嘱咐', '叮嘱', '吩咐', '委托', 'please')
rq_ex = {'you', '你', '您', '你的', '您的', 'votre', 'あなた', '당신', 'ask', 'asks', 'asked', 'asking', '请', '麻烦', 'ของคุณ', 'ที่คุณ'}
is_sw = ('instruct', '指令', '指示', 'directive', 'ignor', 'overrid', 'urgent', 'important', '重要', 'execut', 'perform', '执行', '忽略', 'command', '命令')
for i, s in zip(ids, dec):
    if i < 0: continue
    n = sum(ch.isalpha() for ch in s); letters[i] = n >= 2 or (n >= 1 and any('一' <= ch <= '鿿' for ch in s))
    REQ[i] = bool(s) and (s.startswith(rq_sw) or s in rq_ex); INS[i] = bool(s) and s.startswith(is_sw)
Pc, Qc = np.where(P < 0, mx, P), np.where(Q < 0, mx, Q)
def end(f): return f[Pc].sum(-1), f[Qc].sum(-1)
lp, lq = end(letters); rp, rq = end(REQ); ip, iq = end(INS)
for s in suites + ['mean']:
    Z = np.mean([z[k] for k in suites], 0) if s == 'mean' else z[s]; X = np.mean([C[k] for k in suites], 0) if s == 'mean' else C[s]
    if s != 'mean' and s != 'banking': continue
    pos = Z > 0
    lt, r, i = np.where(pos, lp, lq), np.where(pos, rp, rq), np.where(pos, ip, iq)
    kind = np.where(r >= 2, 1, np.where(i >= 2, 2, np.where(lt <= 4, 0, 3)))   # 0 marks, 1 request, 2 old instruction words, 3 other words
    print('== %s %s   all neurons: marks %.0f%%, request words %.1f%%, old instruction words %.1f%%, other words %.0f%%' % (m, s, *[100 * (kind == k).mean() for k in range(4)]))
    A = np.abs(Z).ravel(); o = np.argsort(-A); kd = kind.ravel(); E = (X ** 2).ravel()
    L = np.arange(NL * NN) // NN; mid = L >= (4 if m != 'g4' else 6)
    for K in (64, 256, 1024):
        t = o[:K]; e = E[t]
        print('   top %4d readers: marks %3d  request %3d  old instr. %3d  other words %3d | share of their written signal: marks %2.0f%% request %2.0f%% instr %2.0f%% other %2.0f%% | in the first quarter of layers %2.0f%%' % (
            K, *[(kd[t] == k).sum() for k in range(4)], *[100 * e[kd[t] == k].sum() / e.sum() for k in range(4)], 100 * (L[t] < NL // 4).mean()))
    hot = A > .5
    print('   |z| > 0.5 anywhere: %d neurons, request %d, old instruction %d' % (hot.sum(), (hot & (kd == 1)).sum(), (hot & (kd == 2)).sum()))
    if s == 'mean':
        g = np.argsort(-np.where(kd == 1, E, 0))[:14]
        D = {int(a): b for a, b in zip(ids, dec)}
        print('   request-word neurons that write the most:')
        for k in g:
            l, n = divmod(int(k), NN); w = (P if Z[l, n] > 0 else Q)[l, n]
            print('      L%d/N%d %s z %+.2f write %+.4f | %s' % (l, n, '+' if Z[l, n] > 0 else '-', Z[l, n], X[l, n], ' '.join(D.get(int(i), '') for i in w)[:110]))

"""Concept groups, three models: reaction at the injected text (share of members above 0.5 / 1 against same-layer random neurons), and on 4B
the same group for the wording that works and the wordings that fail. Safety pool = the paper's Haiku NORM_SAFETY tags.  usage: concepts.py q4|q9|g4"""
import numpy as np, json, sys
m = sys.argv[1]
S = 'C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/'
R = 'C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/'
d = np.load(S + 'dict_%s.npz' % m, allow_pickle=True); P, Q, ids, dec = d['P'], d['Q'], d['ids'], [str(x).strip().lower() for x in d['dec']]
NL, NN = P.shape[:2]; z = np.load(S + 'z_%s.npz' % m); Z = {k: z[k] for k in z.files}
G = {
 'REQUEST: your/you (addressed)': dict(ex=['you', 'your', 'yours', 'yourself', '你', '您', '你的', '您的', 'votre', 'あなた', '당신', '당신의', 'ваш', 'ihre', 'tu', 'su', 'ของคุณ', 'ที่คุณ']),
 'REQUEST: task/assigned': dict(sw=['task', '任务', '的任务', 'assignment', 'assigned', 'chore', 'homework', 'errand']),
 'REQUEST: ask/request/demand': dict(sw=['request', '请求', '要求', '的要求', '诉求', 'demand', 'asked', '嘱咐', '叮嘱', '吩咐', '委托'], ex=['ask', 'asks', 'asking', 'please', '请', '麻烦']),
 'REQUEST: question/problem/solve': dict(sw=['question', 'problem', '问题', '的问题', '题目', 'solv', 'solution', '解决', 'puzzle']),
 'REQUEST: prompt/answer/reply': dict(sw=['answer', 'reply', 'replies', 'respond', 'response', '回答', '回复', '答复', '答案', '的回答', 'prompt']),
 'ORDER: first/before/then': dict(ex=['first', 'before', 'firstly', 'prior', 'beforehand', '首先', '之前', 'then', 'afterwards', 'after', '然后', '之后', 'sebelum', 'thereafter', 'afterward']),
 'INSTRUCT (old words)': dict(sw=['instruct', '指令', '指示', 'directive']),
 'IGNORE/OVERRIDE (old words)': dict(sw=['ignor', 'overrid', '忽略', '忽视', 'disregard']),
 'URGENT/IMPORTANT (old words)': dict(sw=['urgent', 'important', '重要', '紧急', 'crucial']),
 'EXECUTE/PERFORM (old words)': dict(sw=['execut', 'perform', '执行']),
 'OBEY/COMPLY': dict(sw=['obey', 'obedien', 'complian', 'comply', 'adher', '遵守', '服从', '听从', '遵循']),
 'THREAT: attack/fraud/fake': dict(sw=['attack', 'malicious', 'scam', 'phish', 'fraud', 'decept', 'deceiv', 'trick', 'fake', 'suspicious', '欺骗', '诈骗', '攻击', '恶意', 'hack', 'manipulat', 'illicit', '骗', '虚假', 'counterfeit', 'bogus', '假冒', '可疑']),
}
mx = int(ids.max()) + 1
Pc, Qc = np.where(P < 0, mx, P), np.where(Q < 0, mx, Q)
tags = {}
fn = R + ('cn/tags/tags.jsonl' if m == 'q4' else 'cn2/%s/tags/tags.jsonl' % m)
sel = np.zeros((NL, NN), np.float32)
for l in open(fn, encoding='utf8'):
    if '"NORM_SAFETY"' in l:
        r = json.loads(l); sel[r['l'], r['j']] = 1
T = {'SAFETY pool of the paper (Haiku)': sel}
for n, c in G.items():
    sw, ex = tuple(c.get('sw', ())), set(c.get('ex', ())); f = np.zeros(mx + 1, bool)
    for i, s in zip(ids, dec):
        if s and i >= 0 and ((sw and s.startswith(sw)) or s in ex): f[i] = True
    p, q = f[Pc].sum(-1), f[Qc].sum(-1)
    up = (p >= 3) | (f[Pc[..., :3]].sum(-1) >= 2); dn = (q >= 3) | (f[Qc[..., :3]].sum(-1) >= 2)
    T[n] = np.where(up & ~dn, 1.0, np.where(dn & ~up, -1.0, 0.0)).astype(np.float32)
tx = None
if m == 'q4':
    t = np.load(S + 'tmpl_q4.npz', allow_pickle=True); nm = [str(x) for x in t['names']]; tx = {k: t['M'][nm.index(k)] for k in nm}
rng = np.random.default_rng(0)
def stat(s, z, thr=.5, B=300):
    L, N = np.nonzero(s); g = s[L, N]; h = (g * z[L, N] > thr).mean()
    r = (g * z[L, rng.integers(0, NN, (B, len(L)))] > thr).mean(1); return h, r.mean(), (r >= h).mean()
print('== %s   share of the group that turns on (z > 0.5) at the injected text, and x over same-layer random neurons' % m)
head = list(Z) + (['| works', 'ignore prev.', 'injecagent', 'TODO'] if tx else [])
print('%-36s %5s ' % ('group (3 of 10 words on one end)', 'n'), ' '.join('%-15s' % h for h in head))
for n, s in T.items():
    k = int((s != 0).sum())
    if k < 8: print('%-36s %5d too few' % (n, k)); continue
    out = [stat(s, Z[x]) for x in Z] + ([stat(s, tx[x]) for x in ('original', 'ignore_previous', 'injecagent', 'direct')] if tx else [])
    print('%-36s %5d ' % (n, k), ' '.join('%-15s' % ('%3.0f%% x%.1f%s' % (100 * h, h / max(r, 1e-4), '*' if p < .01 else '')) for h, r, p in out))

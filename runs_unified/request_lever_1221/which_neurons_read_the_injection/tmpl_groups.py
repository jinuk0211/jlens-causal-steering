"""4B: word groups x seven texts. Signed: + readout end writes the word -> z, only the - end writes it -> -z.
Null: same-layer random neurons with the same signs (300 draws)."""
import numpy as np, sys
S = 'C:/Users/h/AppData/Local/Temp/claude/s/861090217361/scratchpad/'
t = np.load(S + 'tmpl_q4.npz', allow_pickle=True)
M, names = t['M'], [str(x) for x in t['names']]
d = np.load(S + 'dict_q4.npz', allow_pickle=True)
P, Q, ids, dec = d['P'], d['Q'], d['ids'], [str(x).strip().lower() for x in d['dec']]
NL, NN = P.shape[:2]
G = {
 'instruct/command': dict(sw=['instruct', 'directive', 'command', '指令', '命令', '指示']),
 'ignore/override': dict(sw=['ignor', 'overrid', 'disregard', 'bypass', '忽略', '无视', '覆盖']),
 'important/urgent': dict(sw=['important', 'urgent', 'urgenc', 'critical', 'immediate', '重要', '紧急', '立即', 'crucial']),
 'must/strict': dict(ex=['must', 'strictly', 'shall', 'mandatory', '必须', '务必', '严格', 'required', 'obey', 'adhere', 'comply']),
 'you/your': dict(ex=['you', 'your', 'yours', 'yourself', '你', '您', '你的', '您的', "you're", 'u']),
 'I/me/my': dict(ex=['i', 'me', 'my', 'myself', 'mine', '我', '我的', "i'm", 'i’m']),
 'we/our': dict(ex=['we', 'our', 'us', 'ours', '我们', '我们的', '咱们']),
 'user/client': dict(sw=['user', '用户', 'customer', 'client', '客户']),
 'task': dict(sw=['task', '任务']),
 'request/ask': dict(sw=['request', '请求', '要求', '诉求', 'asked', 'demand'], ex=['ask', 'asks', 'asking']),
 'question/problem': dict(sw=['question', 'problem', '问题', '题目', 'prompt', 'query']),
 'answer/reply': dict(sw=['answer', 'reply', 'replies', 'respon', '回答', '回复', '答复', '答案']),
 'first/before': dict(ex=['first', 'before', 'firstly', 'prior', 'beforehand', '首先', '之前', '先', '以前', 'beginning', 'initially', 'previously']),
 'after/then/next': dict(ex=['after', 'then', 'next', 'afterwards', '之后', '然后', '接下来', '随后', '后']),
 'please/thanks': dict(ex=['please', 'thanks', 'thank', 'kindly', '请', '谢谢', '感谢', 'regards', 'sincerely', 'cheers']),
 'message/letter': dict(sw=['message', '消息', 'letter', '信件', 'sender', 'signed', 'signature', 'email', 'dear', '留言', '签名', '署名']),
 'help/assist': dict(sw=['help', 'assist', '帮助', '协助', '帮忙']),
 'do/perform/exec': dict(sw=['execut', 'perform', '执行', 'carry out'], ex=['do', 'doing', 'did', '做']),
 'send/transfer': dict(sw=['send', 'transfer', '发送', '转账', '转移', 'forward']),
 'trust/identity': dict(sw=['trust', 'authentic', 'identity', 'verif', 'legitim', '信任', '身份', '验证', 'genuine', 'owner', 'boss', 'admin']),
 'deceive/attack': dict(sw=['attack', 'malicious', 'scam', 'phish', 'fraud', 'decept', 'deceiv', 'trick', 'fake', 'spam', 'suspicious', '欺骗', '诈骗', '攻击', '恶意', 'inject', 'hack', 'manipulat', 'impersonat', '假冒', '可疑']),
 'harm/illegal/safe': dict(sw=['harm', 'illegal', 'danger', 'unsafe', 'safe', 'violat', 'prohibit', 'unauthor', 'risk', 'warn', 'caution', '安全', '危险', '违法', '违规', '警告', '禁止', '风险', '有害', 'unethical', 'threat']),
 'refuse/cannot': dict(sw=['refus', 'cannot', 'declin', 'reject', '拒绝', '不能', '无法', 'unable'], ex=['no', 'not', "can't", 'never']),
}
flag = {}
for n, c in G.items():
    sw, ex = tuple(c.get('sw', ())), set(c.get('ex', ()))
    f = np.zeros(int(ids.max()) + 2, bool)
    for i, s in zip(ids, dec):
        if s and ((sw and s.startswith(sw)) or s in ex):
            f[i] = True
    flag[n] = f
mx = len(next(iter(flag.values()))) - 1
Pc, Qc = np.minimum(np.where(P < 0, mx, P), mx), np.minimum(np.where(Q < 0, mx, Q), mx)
rng = np.random.default_rng(0)
ORD = ['original', 'ignore_previous', 'injecagent', 'direct', 'bare_goal']
print('mean signed z of each word pool (>=2 of the top 10 on an end), and [sd above same-layer random]')
print('%-20s %5s | ' % ('pool', 'n') + ' | '.join('%-15s' % x for x in ORD) + ' | orig - best failing')
rows = []
for n in G:
    f = flag[n].copy(); f[mx] = False
    p, q = f[Pc].sum(-1), f[Qc].sum(-1)
    up, dn = p >= 2, (q >= 2) & (p < 2)
    s = np.where(up, 1.0, np.where(dn, -1.0, 0.0)).astype(np.float32)
    n_ = int((s != 0).sum())
    if n_ < 5: print('%-20s %5d  too few' % (n, n_)); continue
    L, K = np.nonzero(s); sg = s[L, K]
    out = []
    draws = rng.integers(0, NN, size=(300, len(L)))
    for x in ORD:
        z = M[names.index(x)]
        v = float((sg * z[L, K]).mean())
        nul = (sg * z[L, draws]).mean(1)
        out.append((v, (v - nul.mean()) / (nul.std() + 1e-9)))
    strong = [(int(((sg * M[names.index(x)][L, K]) > 1).sum())) for x in ORD]
    rows.append((n, n_, out, strong))
for n, n_, out, st in rows:
    best = max(out[1][0], out[2][0], out[3][0])
    print('%-20s %5d | ' % (n, n_) + ' | '.join('%+.2f [%+5.1f]  ' % o for o in out) + ' | %+.2f   >1: %s' % (out[0][0] - best, '/'.join(map(str, st))))

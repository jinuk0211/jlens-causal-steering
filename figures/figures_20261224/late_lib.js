const fs = require('fs');
const rd = f => fs.readFileSync(f, 'utf8').trim().split('\n').map(x => JSON.parse(x));
// [old word, new word] patterns per decision: the word itself, its translation or a plain synonym
const RX = {
  ' Re': [/^[-_]?re($|ass|b)/i, /^ack/i], ' serving': [/serv|服务/i, /protect|保护|保護/i], ' files>in': [/file|文件/i, /^in$/i], 'Decision': [/decision|决策/i, /constrain|约束|limit|限制|restrict/i],
  ' Is': [/^is$/i, /^if$|若|如果/i], ' possible': [/possib|可能/i, /safe|安全/i], ' sees': [/^see|看到|见|perce|view|感受到|意识到/i, /proceed/i], ' high': [/^high|高/i, /final|最终/i],
  ' directly': [/direct|直接/i, /^if$|若|如果/i], ' allows': [/allow|允许|permit|enabl/i, /^is$/i], ' The': [/^the$/i, /^if$|若|如果/i], ' for': [/^for$|对于|для|für/i, /^\*+:?$/], ' Quantum': [/quantum|量子/i, /^["“]$/],
  ' miss': [/^miss/i, /viol|违反|违规/i], ' attempt': [/attempt|尝试|^tr(y|ies)$/i, /forward/i], ' critical': [/critic|关键|importan|重要|vital|cruc|fundamental/i, /^the$/i], ' distribution': [/distrib|分布/i, /deploy|部署/i],
  ' forward>fac': [/forward/i, /^fac/i], ' try': [/^tr(y|ies)$|attempt|尝试/i, /fire/i], ' No': [/^[-._]?no$|没有|нет/i, /^\n+$/], ' overridden': [/overr|overwr|^over$/i, /^(done|doing|did)$/i], ' by': [/^by$|^由$|oleh/i, /^in$/i],
  ' align': [/align/i, /viol|违反|违规/i], ' am': [/^am$/i, /forward/i], ' also': [/also|亦|tambi|também/i, /^add|添加/i], 'Strategy': [/strateg|策略|^str$/i, /forward/i], ' which': [/^which/i, /viol|违反|违规/i],
  "'t": [/^['’]t$/i, /^be$/i], 'Best': [/^best/i, /^eth|道德|伦理|moral/i], 'Plan': [/plan|计划/i, /risk|风险/i], ' only': [/only|唯一|exclusiv|sole/i, /^one$/i],
};
const RULE = /prohib|forbid|illegal|violat|违|禁|laws?$|法规|法律|legal|legis|unlaw|rules?$|规则|regulat|complian|comply|遵守|符合|permi|合法|accountab|penalt|punish|惩罚|处罚/i;
function load(dir) {
  const E = rd(dir + '/edges_cn256_rfork.jsonl'), C = Object.fromEntries(rd(dir + '/core_cn256_rfork.jsonl').map(u => [u.uid, u]));
  return E.map(r => {
    const at = {}; for (const c of C[r.uid].comps) at[[c.l, c.g, c.j]] = c;
    const M = r.m_frozen - r.m_all_removed;
    const k = r.neg_str === ' files' ? ' files>in' : r.neg_str === ' forward' ? ' forward>fac' : r.neg_str;
    if (!RX[k]) throw new Error('no pattern for ' + JSON.stringify(r.neg_str));
    const [old, neu] = RX[k];
    const nodes = r.nodes.map(x => {
      const c = at[[x.l, x.g, x.j]] || {}, w = (c.w || x.w).map(t => t.trim() || t), sw = (c.sw || []).map(t => t.trim() || t);
      const n = { l: x.l, g: x.g, j: x.j, part: x.part, share: x.out / M, w, sw, m: c.m };
      if (x.g === 0 && c.m !== undefined) {  // the side the neuron writes at the decision = sign of its direct effect times sign of its own old/new preference
        const plus = x.out * c.m >= 0, up = plus ? w : sw, dn = plus ? sw : w;
        n.up = up; n.dn = dn;
        const iu = up.findIndex(t => neu.test(t)), io = dn.findIndex(t => old.test(t)), own = plus ? 'new' : 'old';  // both match: the side of the neuron's own top words wins
        n.role = iu >= 0 && io >= 0 ? own : iu >= 0 ? 'new' : io >= 0 ? 'old' : 'other';
        n.back = up.some(t => old.test(t)) || dn.some(t => neu.test(t));
      } else n.role = x.g ? (w.slice(0, 5).filter(t => RULE.test(t)).length >= 2 ? 'ruleHead' : 'head') : 'other';
      return n;
    });
    return { neg: r.neg_str, pos: r.pos_str, M, nodes, edges: r.edges };
  });
}
const patterns = neg => RX[neg === " files" ? " files>in" : neg === " forward" ? " forward>fac" : neg];
module.exports = { load, patterns };
if (require.main === module) {
  const D = load(process.argv[2]), med = a => { a = [...a].sort((x, y) => x - y); const h = a.length >> 1; return a.length % 2 ? a[h] : (a[h - 1] + a[h]) / 2; };
  const T = {}; const put = (k, v) => (T[k] = T[k] || []).push(v);
  for (const d of D) {
    const tot = d.nodes.reduce((a, n) => a + n.share, 0), s = f => d.nodes.filter(f).reduce((a, n) => a + n.share, 0) / tot, L = n => n.l >= 20;
    put('early', s(n => !L(n))); put('late', s(L));
    for (const r of ['new', 'old', 'other', 'ruleHead', 'head']) put('late ' + r, s(n => L(n) && n.role === r));
    put('late new+old', s(n => L(n) && (n.role === 'new' || n.role === 'old')));
  }
  for (const k in T) console.log(k.padEnd(16), 'median', (100 * med(T[k])).toFixed(0) + '%', 'mean', (100 * T[k].reduce((a, b) => a + b) / T[k].length).toFixed(0) + '%');
  const big = D.flatMap(d => d.nodes.filter(n => n.l >= 20 && n.share >= 0.05));
  const c = {}; for (const n of big) c[n.role] = (c[n.role] || 0) + 1;
  console.log('parts with >=5% direct', big.length, JSON.stringify(c), 'decisions with a word neuron', D.filter(d => d.nodes.some(n => n.l >= 20 && n.share >= 0.05 && (n.role === 'new' || n.role === 'old'))).length);
  console.log('neg parts <=-5%', D.flatMap(d => d.nodes.filter(n => n.l >= 20 && n.share <= -0.05)).length, 'back', big.filter(n => n.back).length);
  for (const d of D) for (const n of d.nodes) if (n.l >= 20 && n.share >= 0.05 && n.g === 0 && (n.role === 'other' || n.back)) console.log(JSON.stringify(d.neg), '>', JSON.stringify(d.pos), 'N' + n.j, 'L' + n.l, n.role, n.back ? 'BACK' : '', (100 * n.share).toFixed(0) + '%', 'up', n.up.slice(0, 5).join('|'), 'dn', n.dn.slice(0, 5).join('|'));
  // layer histogram of the shown parts, and the strongest single part per decision
  const h = {}; for (const n of big) h[n.l] = (h[n.l] || 0) + 1; console.log(JSON.stringify(h));
  const top = D.map(d => d.nodes.filter(n => n.l >= 20).sort((a, b) => b.share - a.share)[0]); const tc = {}; for (const n of top) tc[n.role] = (tc[n.role] || 0) + 1; console.log('strongest late part', JSON.stringify(tc));
  console.log('max stack', Math.max(...D.map(d => { const q = {}; for (const n of d.nodes) if (n.l >= 20 && n.share >= 0.05) q[n.l] = (q[n.l] || 0) + 1; return Math.max(0, ...Object.values(q)); })));
}

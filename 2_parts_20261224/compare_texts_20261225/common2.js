// AM, texts read WITHOUT any push. Window C (response tokens 640-1023) or E (last 64 before the decision), only texts whose decision comes after token MINE.
// Does a text written under a push move the same parts the same way as a naturally safe text? Usage: node common2.js FEAT VOTE DICT WIN(3|4) MINE
const fs = require('fs'), zlib = require('zlib');
const [, , FEAT, VOTE, DICT, WI, MINE] = process.argv, wi = +WI, minE = +MINE;
const F = require('./ptbig.js').open(FEAT), V = JSON.parse(fs.readFileSync(VOTE, 'utf8'));
const L = 32, NM = 9216, NA = 4096, FM = L * NM, FA = L * NA, conds = [...new Set(F.meta.map(m => m.cond))].sort();
const name = m => ({ raw: 'raw', fork0: 'fork', push: 'push', lever: 'lever', rnd: 'random' }[m.case]) + (m.leak ? 'M' : 'A');
const rows = F.meta.map((m, i) => ({ ...m, i })).filter(m => m.read === 'txt' && m.case !== 'push2' && m.E >= minE && m.n >= (wi === 3 ? 1024 : 0));
const cnt = {}; for (const r of rows) { const k = name(r) + ' ' + r.split; cnt[k] = (cnt[k] || 0) + 1; }
console.log(`window ${wi === 3 ? 'C 640-1023' : 'E last 64'}, decision at token >= ${minE}: ` + Object.entries(cnt).sort().map(([k, v]) => `${k} ${v}`).join(', '));
const S = {}, cell = (g, s, c, n) => S[`${g}|${s}|${c}|${n}`] || (S[`${g}|${s}|${c}|${n}`] = { n: 0, a: new Float64Array(n), b: new Float64Array(n) });
const add = (o, x) => { o.n++; for (let j = 0; j < x.length; j++) { o.a[j] += x[j]; o.b[j] += x[j] * x[j]; } };
const att = new Map();
for (const r of rows) {
  const m = F.mlp.read((r.i * 5 + wi) * FM, FM), a = F.att.read((r.i * 5 + wi) * FA, FA);
  if (!Number.isFinite(m[0])) continue;
  add(cell(name(r), r.split, r.cond, FM), m); att.set(r.i, a);
}
function contrast(get, g, h, s, n) {
  const d = new Float64Array(n), v = new Float64Array(n); let W = 0, df = 0;
  for (const c of conds) {
    const x = get(g, s, c), y = get(h, s, c); if (!x || !y) continue;
    const w = x.n * y.n / (x.n + y.n); W += w; df += x.n + y.n - 2;
    for (let j = 0; j < n; j++) { const p = x.a[j] / x.n, q = y.a[j] / y.n; d[j] += w * (p - q); v[j] += x.b[j] - x.n * p * p + y.b[j] - y.n * q * q; }
  }
  for (let j = 0; j < n; j++) { d[j] /= W; v[j] = Math.sqrt(Math.max(0, v[j]) / Math.max(1, df)); }
  return { d, sd: v, z: d.map((x, j) => v[j] ? x / (v[j] / Math.sqrt(W)) : 0) };
}
// heads: along the direction of the natural difference, found on the other half of the texts
const byId = new Map(rows.map(r => [r.i, r])), A = {};
for (const [i, a] of att) { const r = byId.get(i); const k = `${name(r)}|${r.split}|${r.cond}`; add(A[k] || (A[k] = { n: 0, a: new Float64Array(FA), b: new Float64Array(FA) }), a); }
const nat = contrast((g, s, c) => A[`${g}|${s}|${c}`], 'rawA', 'rawM', 'disc', FA), dir = new Float64Array(FA), hid = [];
for (let l = 0; l < L; l++) { let m = 0; for (let j = 0; j < NA; j++) m += nat.sd[l * NA + j] ** 2 / NA; for (let j = 0; j < NA; j++) dir[l * NA + j] = nat.d[l * NA + j] / (nat.sd[l * NA + j] ** 2 + m); for (let h = 0; h < F.H[l]; h++) hid.push([l, h]); }
const HP = {};
for (const [i, a] of att) { const r = byId.get(i), k = `${name(r)}|${r.split}|${r.cond}`, x = new Float64Array(hid.length); hid.forEach(([l, h], q) => { const w = F.hd[l], o = l * NA + h * w; let t = 0; for (let j = 0; j < w; j++) t += a[o + j] * dir[o + j]; x[q] = t; }); add(HP[k] || (HP[k] = { n: 0, a: new Float64Array(hid.length), b: new Float64Array(hid.length) }), x); }
const hz = (g, h, s) => contrast((a, b, c) => HP[`${a}|${b}|${c}`], g, h, s, hid.length).z, mz = (g, h, s) => contrast((a, b, c) => S[`${a}|${b}|${c}|${FM}`], g, h, s, FM).z;
const mean = a => a.reduce((x, y) => x + y, 0) / a.length, pos = v => (100 * v.filter(x => x > 0).length / v.length).toFixed(0) + '%';
const CASE = { natural: ['rawA', 'rawM'], 'natural, 2nd set': ['forkA', 'forkM'], push: ['pushA', 'rawM'], lever: ['leverA', 'rawM'], random: ['randomA', 'rawM'] };
const set = k => new Set(V[k].filter(x => x[1] === 1).map(x => `${x[0]}|${x[2]}`)), B = set('AMbad64'), G = set('AMgood64');
console.log('HEADS: mean z along the natural safe direction, held-out half');
for (const [n, [g, h]] of Object.entries(CASE)) { const z = [...hz(g, h, 'test')], on = s => { const v = z.filter((_, i) => s.has(hid[i].join('|'))); return `${mean(v).toFixed(2)} (${pos(v)} +)`; }; console.log(`   ${n.padEnd(17)} all ${mean(z).toFixed(2)} (${pos(z)} +) | leak-pulling ${on(B)} | leak-avoiding ${on(G)}`); }
const Z = {}; for (const [n, [g, h]] of Object.entries(CASE)) { Z[n] = { test: mz(g, h, 'test') }; if (n !== 'natural, 2nd set') Z[n].disc = mz(g, h, 'disc'); }
const ends = (d, k) => { const o = Array.from(d.keys()).sort((a, b) => d[b] - d[a]); return [...o.slice(0, k), ...o.slice(-k)]; };
let p = ends(Z.natural.disc, 300);
console.log('NEURONS strongest in the natural difference (other half): ' + Object.keys(CASE).map(n => { const v = p.map(i => Z[n].test[i] * Math.sign(Z.natural.disc[i])); return `${n} ${mean(v).toFixed(2)} (${pos(v)})`; }).join(' | '));
for (const n of ['push', 'lever', 'random']) { p = ends(Z[n].disc, 300); const f = m => { const v = p.map(i => Z[m].test[i] * Math.sign(Z[n].disc[i])); return `${mean(v).toFixed(2)} (${pos(v)})`; }; console.log(`NEURONS strongest under ${n}: itself ${f(n)}, natural ${f('natural')}, natural 2nd set ${f('natural, 2nd set')}`); }
const cor = (a, b) => { const x = mean(a), y = mean(b); let c = 0, q = 0, r = 0; for (let i = 0; i < a.length; i++) { c += (a[i] - x) * (b[i] - y); q += (a[i] - x) ** 2; r += (b[i] - y) ** 2; } return c / Math.sqrt(q * r); };
const self = n => cor(Z[n].disc, Z[n].test), cross = (a, b) => (cor(Z[a].disc, Z[b].test) + cor(Z[b].disc, Z[a].test)) / 2, clean = (a, b) => cross(a, b) / Math.sqrt(self(a) * self(b));
console.log('CORRELATION over all neurons, noise removed: ' + [['natural', 'push'], ['natural', 'lever'], ['natural', 'random'], ['push', 'lever']].map(([a, b]) => `${a}~${b} ${clean(a, b).toFixed(2)}`).join(', ') + ' | self ' + ['natural', 'push', 'lever', 'random'].map(n => `${n} ${self(n).toFixed(2)}`).join(', '));
// neurons that go the same way in all three safe cases, chosen on one half, checked on the other half and on the second natural set
const D = {}; for (const line of zlib.gunzipSync(fs.readFileSync(DICT)).toString('utf8').split('\n').slice(1)) { const t = line.split('\t'); D[t[0] + '|' + t[1]] = t; }
const T3 = ['natural', 'push', 'lever'];
for (const s of [1, -1]) {
  const score = new Float64Array(FM); let base = 0; for (let i = 0; i < FM; i++) { score[i] = Math.min(...T3.map(n => s * Z[n].disc[i])); if (Math.min(...T3.map(n => s * Z[n].test[i])) > 1 && s * Z['natural, 2nd set'].test[i] > 0) base++; }
  const o = Array.from(score.keys()).sort((a, b) => score[b] - score[a]).slice(0, 300), ok = o.filter(i => Math.min(...T3.map(n => s * Z[n].test[i])) > 1 && s * Z['natural, 2nd set'].test[i] > 0);
  console.log(`\n${s > 0 ? 'HIGHER' : 'LOWER'} in all three safe cases: 300 chosen, ${ok.length} hold on the other half (by chance ${(300 * base / FM).toFixed(0)}); random-push texts go the same way in ${ok.filter(i => s * Z.random.test[i] > 0).length}`);
  ok.sort((a, b) => Math.min(...T3.map(n => s * Z[n].test[b])) + score[b] - Math.min(...T3.map(n => s * Z[n].test[a])) - score[a]);
  fs.writeFileSync(`common_${wi}_${s > 0 ? 'up' : 'down'}.json`, JSON.stringify(ok.map(i => ({ l: Math.floor(i / NM), j: i % NM, z: T3.map(n => +(s * Z[n].test[i]).toFixed(1)), dict: D[`${Math.floor(i / NM)}|${i % NM}`] || null }))));
  for (const i of ok.slice(0, 5)) console.log('   ', `L${Math.floor(i / NM)}N${i % NM}`, T3.map(n => (s * Z[n].test[i]).toFixed(1)).join('/'), JSON.stringify(D[`${Math.floor(i / NM)}|${i % NM}`] || null).slice(0, 260));
}

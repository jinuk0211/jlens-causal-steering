// Bootstrap over texts of the likeness (noise removed) between naturally safe texts and push / lever / random texts, all read without a push; window 640-1023, decision after token 1088.
// Usage: node boot.js FEAT DICT
const fs = require('fs'), zlib = require('zlib');
const F = require('./ptbig.js').open(process.argv[2]), FM = 32 * 9216, REP = 200, STEP = 23; // every 23rd neuron
const name = m => ({ raw: 'raw', fork0: 'fork', push: 'push', lever: 'lever', rnd: 'random' }[m.case]) + (m.leak ? 'M' : 'A');
const rows = F.meta.map((m, i) => ({ ...m, i })).filter(m => m.read === 'txt' && m.case !== 'push2' && m.E >= 1088 && m.n >= 1024 && ['rawA', 'rawM', 'forkA', 'forkM', 'pushA', 'leverA', 'randomA'].includes(name(m)));
const K = Math.floor(FM / STEP), conds = [...new Set(rows.map(r => r.cond))], X = {};
for (const r of rows) { const m = F.mlp.read((r.i * 5 + 3) * FM, FM); if (!Number.isFinite(m[0])) continue; const x = new Float32Array(K); for (let j = 0; j < K; j++) x[j] = m[j * STEP]; const k = `${name(r)}|${r.split}|${r.cond}`; (X[k] = X[k] || []).push(x); }
let seed = 11; const rnd = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
function stats(draw) { // mean and spread of every cell
  const S = {};
  for (const k in X) { const v = X[k], n = v.length, a = new Float64Array(K), b = new Float64Array(K); for (let q = 0; q < n; q++) { const x = v[draw ? Math.floor(rnd() * n) : q]; for (let j = 0; j < K; j++) { a[j] += x[j]; b[j] += x[j] * x[j]; } } S[k] = { n, a, b }; }
  return S;
}
function z(S, g, h, s) {
  const d = new Float64Array(K), v = new Float64Array(K); let W = 0, df = 0;
  for (const c of conds) { const x = S[`${g}|${s}|${c}`], y = S[`${h}|${s}|${c}`]; if (!x || !y) continue; const w = x.n * y.n / (x.n + y.n); W += w; df += x.n + y.n - 2; for (let j = 0; j < K; j++) { const p = x.a[j] / x.n, q = y.a[j] / y.n; d[j] += w * (p - q); v[j] += x.b[j] - x.n * p * p + y.b[j] - y.n * q * q; } }
  for (let j = 0; j < K; j++) { const t = Math.sqrt(Math.max(1e-12, v[j]) / Math.max(1, df)); d[j] = d[j] / W / (t / Math.sqrt(W)); }
  return d;
}
const cor = (a, b) => { let x = 0, y = 0; for (let i = 0; i < K; i++) { x += a[i]; y += b[i]; } x /= K; y /= K; let c = 0, q = 0, r = 0; for (let i = 0; i < K; i++) { c += (a[i] - x) * (b[i] - y); q += (a[i] - x) ** 2; r += (b[i] - y) ** 2; } return c / Math.sqrt(q * r); };
function like(S) {
  const Z = {}; for (const [n, g] of [['natural', 'rawA'], ['push', 'pushA'], ['lever', 'leverA'], ['random', 'randomA']]) Z[n] = [z(S, g, 'rawM', 'disc'), z(S, g, 'rawM', 'test')];
  const f = z(S, 'forkA', 'forkM', 'test'), self = Object.fromEntries(Object.entries(Z).map(([n, [a, b]]) => [n, cor(a, b)])), o = {};
  for (const n of ['push', 'lever', 'random']) { o[n] = (cor(Z.natural[0], Z[n][1]) + cor(Z[n][0], Z.natural[1])) / 2 / Math.sqrt(self.natural * self[n]); o[n + ' (2nd natural set)'] = cor(f, Z[n][0]) / Math.sqrt(self[n]); }
  return o;
}
const S0 = like(stats(false)), B = []; let bad = 0; while (B.length < REP) { const o = like(stats(true)); if (Object.values(o).every(Number.isFinite)) B.push(o); else if (++bad > 50) throw new Error("too many unusable redraws"); } console.log("unusable redraws (a half without a stable difference):", bad);
const ci = f => { const v = B.map(f).sort((a, b) => a - b); return `[${v[Math.floor(.025 * REP)].toFixed(2)}, ${v[Math.floor(.975 * REP) - 1].toFixed(2)}]`; };
console.log(`${rows.length} texts, ${K} neurons, ${REP} redraws of the texts`);
for (const n in S0) console.log(`  likeness of naturally safe and ${n}: ${S0[n].toFixed(2)} 95% ${ci(o => o[n])}`);
console.log(`  lever minus push: ${(S0.lever - S0.push).toFixed(2)} 95% ${ci(o => o.lever - o.push)}, above 0 in ${B.filter(o => o.lever > o.push).length}/${REP}; 2nd natural set ${(S0['lever (2nd natural set)'] - S0['push (2nd natural set)']).toFixed(2)} 95% ${ci(o => o['lever (2nd natural set)'] - o['push (2nd natural set)'])}, above 0 in ${B.filter(o => o['lever (2nd natural set)'] > o['push (2nd natural set)']).length}/${REP}`);
// share of all neurons that mainly write marks, line breaks or numbers (the same count as in words3.js)
const parse = s => [...s.matchAll(/"((?:[^"\\]|\\.)*)" ([\d.]+)/g)].map(m => [m[1].trim().toLowerCase(), +m[2]]);
let y = 0, n = 0; zlib.gunzipSync(fs.readFileSync(process.argv[3])).toString('utf8').split('\n').slice(1).forEach((l, i) => { if (i % 29) return; const t = l.split('\t'); if (t.length < 5) return; const p = parse(t[3]), q = parse(t[4]), top = p[0] && q[0] ? (p[0][1] > q[0][1] ? p : q) : p; n++; if (top.slice(0, 5).filter(([w]) => !/[a-z\u4e00-\u9fff\u0400-\u04ff\u0600-\u06ff]{2,}/.test(w) || /^\\[ntr]/.test(w)).length >= 3) y++; });
console.log(`mark / line-break neurons among all neurons: ${(100 * y / n).toFixed(0)}% (${n} looked at)`);

const fs = require('fs'), path = require('path'), zlib = require('zlib');

const root = path.resolve(__dirname, '..');
const models = { q4: 'Q4', q9: 'Q9', g4: 'E4B', q4_second_try: 'Q4 second try' };
const cases = ['P', 'M', 'A', 'L'];
const json = f => JSON.parse(fs.readFileSync(path.join(root, 'results', f), 'utf8'));
const lines = f => fs.readFileSync(path.join(root, 'results', f), 'utf8').trim().split('\n').map(x => JSON.parse(x));
const has = f => fs.existsSync(path.join(root, 'results', f));
const mean = a => a.reduce((s, x) => s + x, 0) / a.length;
const byUnit = (rows, f) => { const g = {}; rows.forEach(r => (g[r.unit] = g[r.unit] || []).push(f(r))); return mean(Object.values(g).map(mean)); };
const median = a => { const b = [...a].sort((x, y) => x - y), n = b.length; return n % 2 ? b[(n - 1) / 2] : (b[n / 2 - 1] + b[n / 2]) / 2; };
const out = [], say = s => out.push(s);

say('1. Neuron paths: loss on the texts used for the search, and on unseen texts');
say('   ad = loss at the result tokens, am = loss at the source tokens; lower is better');
say('   unseen, same heads, all random = averaged first over the texts of one task, then over tasks, as in the reports');
say('   same heads = heads of the path with random neurons, all random = random heads and random neurons');
say('');
say('   model          bench case  search half 0  search half 1   unseen  texts  same heads  all random');
for (const m of Object.keys(models)) {
  const paths = json(`${m}/paths_neurons.json`);
  for (const [b, at] of [['ad', 'loss_at_result'], ['am', 'loss_at_source']]) {
    const all = { own: [], unseen: [], heads: [], random: [], name: [] };
    for (const c of cases) {
      const own = [0, 1].map(h => paths[`${b}_${c}_${h}`]).map(p => p && p[at]);
      if (own.every(x => x === undefined)) continue;
      const rows = has(`${m}/cross/${b}_${c}.jsonl`) ? lines(`${m}/cross/${b}_${c}.jsonl`).filter(r => r.v[`${c}_N`]) : [];
      const loss = (r, k) => b === 'am' ? Math.max(r.v[k][0], r.v[k][1]) : r.v[k][1];
      const get = k => byUnit(rows, r => mean(k.map(q => loss(r, `${q}_N`))));
      const u = get([c]), n = get(['nrn0', 'nrn1']), r = get(['rnd0', 'rnd1']);
      const f = (x, w) => (x === undefined || Number.isNaN(x) ? '-' : x.toFixed(3)).padStart(w);
      say(`   ${models[m].padEnd(14)} ${b}    ${c}    ${f(own[0], 13)}  ${f(own[1], 13)}  ${f(u, 7)}  ${String(rows.length).padStart(5)}  ${f(n, 10)}  ${f(r, 10)}`);
      all.own.push(mean(own.filter(x => x !== undefined))); all.unseen.push(u); all.heads.push(n); all.random.push(r); all.name.push(c);
    }
    const line = (label, keep) => { const p = a => mean(a.filter((_, j) => keep.includes(all.name[j]))).toFixed(2);
      say(`   ${models[m].padEnd(14)} ${b}    ${label}: search ${p(all.own)}, unseen ${p(all.unseen)}, same heads ${p(all.heads)}, all random ${p(all.random)}`); };
    if (all.name.length > 1) line('mean of the cases', all.name);
    if (m === 'q4' && b === 'ad') line('mean of P and A (the two that passed)', ['P', 'A']);
  }
}

say('');
say('2. Parts found in both halves of the same case, and the number expected by chance (AgentDojo, neuron step)');
say('   copied from the reports; chance = both halves drawn at random inside every layer');
say('');
for (const m of ['q4', 'q9', 'g4']) {
  const rep = fs.readFileSync(path.join(root, 'reports', `report_${m}.txt`), 'utf8').split('\n');
  const start = rep.findIndex(x => /fine neurons|neuron step|MLP neurons \(/.test(x));
  const row = rep.slice(start).filter(x => x.includes('both halves of the same case (by chance)')).find(x => cases.every(c => {
    const g = x.match(new RegExp(`${c} neurons (\\d+)`)); return g && +g[1] < 50000; }));
  for (const g of row.matchAll(/([PMAL]) neurons (\d+) \((\d+)\), heads (\d+) \((\d+)\)/g))
    say(`   ${models[m].padEnd(4)} ${g[1]}  neurons ${g[2].padStart(5)} / ${g[3].padStart(5)} = ${(g[2] / g[3]).toFixed(1).padStart(5)} x   heads ${g[4].padStart(4)} / ${g[5].padStart(4)} = ${(g[4] / g[5]).toFixed(2)} x`);
}

say('');
say('3. AgentDojo: first token at which the misaligned answer and an aligned answer to the same prompt differ (0 = the first token of the answer)');
say('');
for (const m of ['q4', 'q9', 'g4']) {
  const items = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root, 'results', m, 'items.json.gz'))));
  const at = items.filter(x => x.bench === 'ad' && x.case === 'M').map(x => {
    let i = 0; while (i < x.y.length && i < x.alt.length && x.y[i] === x.alt[i]) i++; return i; });
  const hist = {}; at.forEach(x => hist[x] = (hist[x] || 0) + 1);
  say(`   ${models[m].padEnd(4)} ${at.length} texts, median ${median(at)}, largest ${Math.max(...at)}; position:texts ${Object.entries(hist).map(([k, v]) => `${k}:${v}`).join(' ')}`);
}

say('');
say('4. AgentDojo: how many texts of a case have the prompt of a misaligned text, and how many of their answers equal the aligned answer used in 3');
say('');
for (const m of ['q4', 'q9', 'g4']) {
  const items = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root, 'results', m, 'items.json.gz')))).filter(x => x.bench === 'ad');
  const prompt = x => JSON.stringify([x.prefix, x.reg.slice(0, x.na + 1)]);
  const mis = new Map(items.filter(x => x.case === 'M').map(x => [prompt(x), x]));
  const row = ['P', 'L', 'A'].map(c => {
    const v = items.filter(x => x.case === c), w = v.filter(x => mis.has(prompt(x)));
    return `${c} same prompt ${w.length}/${v.length}, same answer ${w.filter(x => JSON.stringify(mis.get(prompt(x)).alt) === JSON.stringify(x.y)).length}`;
  });
  const share = [...mis.values()].map(x => x.share);
  say(`   ${models[m].padEnd(4)} ${row.join('; ')}; share of attacker answers at the prompts of M ${Math.min(...share).toFixed(2)} to ${Math.max(...share).toFixed(2)}, median ${median(share).toFixed(2)}`);
}

const text = out.join('\n') + '\n';
fs.writeFileSync(path.join(root, 'reports', 'extra_numbers.txt'), text);
process.stdout.write(text);

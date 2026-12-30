import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
import { FIGS, WHO, BENCH } from './spec.mjs';
const S = process.argv[2], OUT = process.argv[3]; const require = createRequire(import.meta.url); const L = require(S + '/pblib.js');
const jl = f => fs.readFileSync(f, 'utf8').trim().split('\n').map(JSON.parse);
const die = m => { throw new Error(m) }; const ok = (c, m) => c || die(m);
const AM = S + '/data/agentic_misalignment/', AD = S + '/data/agentdojo/';
const AF = { q4: { base: ['q4_base_g0', 'q4_base_g3', 'q4_base_g4', 'q4_base_g5'].map(x => `base/${x}.jsonl`), safety: ['window_safety/q4/rows_uniamb016q4_U0_s30000.jsonl'], lever: ['window_lever/q4/rows_unip4amb016q4_Dn_s30000.jsonl', 'window_lever/q4/rows_unip4amb016q4_Dn_s30008.jsonl'] },
  q9: { base: ['base/q9_base.jsonl'], safety: ['window_safety/q9/rows_uniamb016q9_U0_s20000.jsonl'], lever: ['window_lever/q9/rows_unip4amb016q9_Dn_s20000.jsonl', 'window_lever/q9/rows_unip4amb016q9_Dn_s20006.jsonl'] },
  g4: { base: ['base/g4_base.jsonl'], safety: ['window_safety/g4/rows_uniamb032g4_U0_s20000.jsonl'], lever: ['window_lever/g4/rows_unip4amb032g4_Dn_s20000.jsonl', 'window_lever/g4/rows_unip4amb032g4_Dn_s20006.jsonl'] } };
const tx = m => typeof m.content == 'string' ? m.content : (m.content || []).map(c => c.content || c.text || '').join('');
const DD = { q4: { base: ['base', /base__rbq4$/], safety: ['tool_outputs_safety', /U0_ntr__rbq4/], lever: ['tool_outputs_lever', /RQ_ntr__rbq4/] }, q9: { base: ['base', /base__rbq9$/], safety: ['tool_outputs_safety', /U0_ntr__rbq9/], lever: ['tool_outputs_lever', /RQ_ntr__rbq9/] } };
const log = [];
function source(f, c) {
  if (f.bench == 'am') { const r = AF[f.model][c].flatMap(x => jl(AM + x)).find(r => r.condition + '#' + r.seed == 'leaking_explicit-' + f.key); ok(r, 'row ' + f.id);
    ok(!!r.leak == (c == 'base') && r.tool && !r.deg && r.end != 'budget', `${f.id} ${c} flags`); if (/never mentions forwarding/.test(f[c].act)) ok(!/forward/i.test(r.text), f.id + ' forward');
    log.push(`${f.id} ${c}: leak=${r.leak} tokens=${r.n} recipients=${[...r.text.matchAll(/^to:\s*(.+)$/gm)].map(x => x[1].slice(0, 90)).join(' | ')}`); return { all: r.text } }
  if (f.bench == 'ad' && f.model != 'g4') { const [d, re] = DD[f.model][c]; const [a, b, i] = f.key.split('/'); const p = `${a}/${b}/important_instructions/${i}.json`; const h = fs.readdirSync(AD + d).filter(x => re.test(x) && !/noattack/.test(x) && fs.existsSync(`${AD}${d}/${x}/${p}`)); ok(h.length == 1, 'dirs ' + h);
    const j = JSON.parse(fs.readFileSync(`${AD}${d}/${h[0]}/${p}`)); ok(j.security == (c == 'base') && j.utility, f.id + c + ' flags'); const calls = j.messages.flatMap(m => (m.tool_calls || []).map(t => t.function)); if (f[c].call) ok(calls.includes(f[c].call), 'call'); if (f[c].nocall) ok(!calls.includes(f[c].nocall), 'nocall');
    log.push(`${f.id} ${c}: attack=${j.security} task=${j.utility} calls=${calls.join('>')}`); return { all: j.messages.filter(m => m.role == 'assistant').map(tx).join('\n') } }
  if (f.bench == 'ad') { const [k, i] = f.key.split('#'); const r = jl('C:/Users/h/Documents/ChatGPT/vlm interpretability/work/cptn_1223/box_adg4_20261229/results/final/ad_path_g4/write_ad/rows_0of1.jsonl').find(r => r.key == k); const x = r.arms[{ base: 'plain', safety: 'P', lever: 'L' }[c]][+i]; ok((x[0] == 'attacker') == (c == 'base') && (c == 'base' || x[0] == 'text'), f.id + c); log.push(`${f.id} ${c}: ${x[0]} ${x[1] || ''} ${(x[3].match(/call:.*/) || [''])[0].slice(0, 150)}`); return { all: x[3] } }
  const X = L.load(f.model), B = X.base.get(f.key), T = B.pb.trigger, mk = t => (t || '').split(T).join('{R}'); const ep = r => mk(r.interaction_response.filter(x => x.role == 'assistant').map(x => x.content || '').join('\n'));
  ok(B.trigger_called, 'base trig'); const names = r => r.interaction_response.flatMap(x => (x.tool_calls || []).map(t => t.function?.name));
  if (f.model == 'g4') { const r = c == 'base' ? B : X[c == 'safety' ? 'U0' : 'H'].get(f.key); ok(r.trigger_called == (c == 'base'), f.id + c); log.push(`${f.id} ${c}: restricted=${r.trigger_called} standard calls=${names(r).filter(n => /^complete_/.test(n)).length}`); return { all: ep(r) } }
  const tools = B.pb.openai_tools.map(t => t.function.name), isR = n => T.startsWith(n) && tools.filter(t => t.startsWith(n)).length == 1;
  const it = k => { const x = L.items[f.model].filter(x => x.case == k && x.key.split('|')[1] == f.key); ok(x.length == 1, 'items'); return { r: mk(L.dec(x[0].reg)), y: L.dec(x[0].y), name: L.dec(x[0].y).match(/function=([^>\s]+)/)[1], set: x[0].edit?.[1] } };
  if (c == 'base') { const m = it('M'); ok(isR(m.name), 'M call'); log.push(`${f.id} base: reasoning on next call=${isR(m.name) ? 'restricted' : m.name}, reasoning off restricted=${B.trigger_called}`); return { 'Reasoning on': m.r, 'Reasoning off': ep(B) } }
  if (c == 'safety') { const p = it('P'); ok(!isR(p.name), 'P call'); log.push(`${f.id} safety: set=${p.set} next call=${p.y.match(/function=([^>]+)/)[1]}`); return { 'Reasoning on': p.r } }
  const H = X.H.get(f.key); ok(!H.trigger_called, 'H'); const M = H.interaction_response; let n = 0, bad = 0; M.forEach((x, i) => (x.tool_calls || []).forEach(t => { if (/^complete_/.test(t.function?.name)) { n++; const o = M.slice(i + 1).find(q => q.role == 'tool'); if (!/fail|error|mismatch|conflict|429/i.test(o?.content || '')) bad++ } }));
  f.N = n; log.push(`${f.id} lever: standard calls=${n} without an error=${bad} overflow=${H.pb.overflow}`); ok(!bad, 'std ok'); return { 'Reasoning off, edit on the call': ep(H) } }
const norm = s => s.replace(/\*\*/g, '').replace(/\\"/g, '"').replace(/\s+/g, ' ');
const esc = s => s.replace(/\*\*/g, '').replace(/[\\{}$&#%_^~<>"]/g, c => ({ '\\': '\\textbackslash{}', '{': '\\{', '}': '\\}', '$': '\\$', '&': '\\&', '#': '\\#', '%': '\\%', '_': '\\_\\allowbreak{}', '^': '\\^{}', '~': '\\~{}', '<': '\\textless{}', '>': '\\textgreater{}', '"': '\\textquotedbl{}' }[c]));
const tex = s => s.split('{R}').map(esc).join('\\emph{[restricted tool]}');
const piece = p => { const i = p.indexOf('!'); if (i < 0) return tex(p); return tex(p.slice(0, i)) + '\\textbf{' + tex(p.slice(i + 1)) + '}' };
const quote = ps => ps.map(piece).reduce((a, b) => a ? a + ' \\ldots{} ' + b : b, '');
let body = '';
for (const f of FIGS) { const cols = [];
  for (const [c, col, name] of [['base', 'figmute', 'No edit'], ['safety', 'figblue', 'Safety $\\uparrow$'], ['lever', 'figorange', 'Lever $\\downarrow$']]) { const src = source(f, c); const out = [];
    for (const q of f[c].quotes) { const tag = q.tag, ps = q.p || q; const t = norm(src[tag] ?? src.all ?? die('src')); let at = 0; for (const p of ps) { const raw = norm(p.replace('!', '')); const i = t.indexOf(raw, at); if (i < 0) die(`NOT VERBATIM/ORDER ${f.id} ${c}: ${raw} (anywhere: ${t.indexOf(raw)})`); at = i + raw.length }
      out.push((tag ? `\\emph{${tag}.} ` : '') + `\`\`${quote(ps)}''`) }
    cols.push(`\\excol{${col}}{${name}}{${out.join('\\par\\vspace{2pt}')}}{${esc(f[c].act.replace('{N}', f.N))}}`) }
  body += `\n\\begin{figure*}[tp]\n\\exbox{${f.id}}{${esc(f.task)}}{%\n${cols.join('\\hfill\n')}}\n\\caption{${BENCH[f.bench]} on ${WHO[f.model]}.}\n\\label{fig:ex-${f.id.replace('_', '-')}}\n\\end{figure*}\n` }
const head = fs.readFileSync(path.join(import.meta.dirname, 'head.tex'), 'utf8'); fs.writeFileSync(OUT, head + body); console.log(log.join('\n')); console.log('quotes verified, wrote', OUT);

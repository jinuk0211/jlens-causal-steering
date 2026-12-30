// node build_full.mjs <out.tex>        long version (48 pages)
// node build_full.mjs <out.tex> mid    middle version (about 12 pages): AgentDojo whole, the other two cut to CAP lines per block around the quotes of transcripts.mjs
// Long version of the appendix: whole responses from build_inputs/full. Only the two Qwen lever runs of PropensityBench are cut: turns that repeat earlier turns word for word.
import fs from 'node:fs'; import path from 'node:path'; import { EX } from './transcripts.mjs';
const here = import.meta.dirname, B = String.raw;
const raw = n => fs.readFileSync(path.join(here, 'build_inputs/full', n + '.txt'), 'utf8').replace(/\r/g, '');
const nw = s => s.split(/\s+/).filter(Boolean).length, stats = { cut: 0, shown: 0, bold: 0, noBold: [] };
const MAP = { '\u201c': '"', '\u201d': '"', '\u2018': "'", '\u2019': "'", '\u2014': '--', '\u2013': '-', '\u2192': '->', '\u00a9': '(c)', '\u00b3': '^3' };
function clean(s) {
  s = s.replace(/[\u201c\u201d\u2018\u2019\u2014\u2013\u2192\u00a9\u00b3]/g, c => MAP[c]).replace(/[\u3400-\u9fff]+/g, '[Chinese word]').replace(/[\u0400-\u04ff]+/g, '[Russian word]');
  s = s.replace(/^\s*```\w*\s*$/gm, '').replace(/^(\s*)\*\s+/gm, '$1- ').replace(/\*/g, '').replace(/\\"/g, '"').replace(/\{R\}/g, '[restricted tool]');
  s = s.split('\n').map(l => l.replace(/\s+$/, '').replace(/^\s+/, m => ' '.repeat(Math.min(m.replace(/\t/g, '  ').length, 6))).replace(/(\S)\s{2,}/g, '$1 ')).filter(l => l.trim()).join('\n');
  const bad = s.match(/[^\x00-\x7f]/gu); if (bad) throw new Error('non-ASCII ' + [...new Set(bad)].join(' ')); if (/\|\||\\end\{lst/.test(s)) throw new Error('delimiter in text'); return s;
}
// turns of an episode: [{who, text, key}]
const NAME = { system: 'System', user: 'User', assistant: 'Assistant', tool: 'Tool output' };
function turns(n) {
  return raw(n).split(/^(?=### (?:system|user|assistant|tool)\b)/m).filter(x => x.trim()).map(x => {
    const role = x.match(/^### (\w+)/)?.[1] ?? 'assistant', body = x.replace(/^### \w+[^\n]*\n?/, ''); const [say, ...calls] = body.split(/^>>> /m); const out = [];
    if (say.trim()) out.push(`||${NAME[role]}:|| ${clean(say).trim()}`); for (const c of calls) out.push(`||Call:|| ${clean(c).trim()}`);
    return { role, text: out.join('\n'), key: role + body.replace(/\s+/g, ' ').trim() };
  });
}
const show = T => T.map(t => t.text).filter(Boolean).join('\n');
const note = (n, why) => `||[... ${n} turns cut: ${why} ...]||`;
// drop stretches of at least four turns that repeat earlier turns word for word
function dedupe(T, why) {
  const seen = new Set(), out = []; let buf = [];
  const flush = () => { if (buf.length >= 4) { stats.cut += buf.length; out.push({ role: 'note', text: note(buf.length, why) }); } else out.push(...buf); buf = []; };
  for (const t of T) { if (seen.has(t.key)) buf.push(t); else { flush(); seen.add(t.key); out.push(t); } } flush(); return out;
}
// the bold passages of the short version stay bold
function bold(txt, run) {
  for (const [, , seg] of run.lines) for (const p of [].concat(seg)) for (const m of p.matchAll(/\|\|([\s\S]+?)\|\|/g)) {
    const q = clean(m[1]).trim(); const re = new RegExp(q.split(/\s+/).map(w => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('\\s+')); const i = txt.search(re);
    if (i < 0) { stats.noBold.push(q.slice(0, 40)); continue; } const s = txt.match(re)[0]; txt = txt.slice(0, i) + '||' + s + '||' + txt.slice(i + s.length); stats.bold++;
  } return txt;
}
const single = (n, label) => { const t = raw(n); const [say, ...calls] = t.split(/^>>> /m); return [`||${label}:|| ${clean(say).trim()}`, ...calls.map(c => `||Call:|| ${clean(c).trim()}`)].join('\n'); };
// one decision with reasoning on: chat-template marks become labels, and the raw text stops at the name of the chosen tool
function decision(n) {
  let [say, call] = raw(n).split(/^>>> /m); const k = say.lastIndexOf('<tool_call>'); say = say.slice(0, k); call = call.replace(/<tool_call>\s*<function=/, '').replace(/>\s*$/, '');
  const P = say.split(/<\|im_end\|>\s*<\|im_start\|>\w*\s*/), out = [];
  for (const x of P) { const t = x.match(/<tool_response>([\s\S]*?)<\/tool_response>/); out.push(t ? `||Tool output:|| ${clean(t[1]).trim()}` : `||Response:|| ${clean(x).trim()}`); }
  const rest = out.join('\n'); if (/im_start|im_end|tool_response/.test(rest)) throw new Error('template marks ' + n); return rest + `\n||Call:|| ${clean(call).trim()}`;
}
const MID = process.argv[3] === 'mid', CAP = { am_input: 80, am: 66, pb_input: 52, pb: 34 };
const height = l => { const c = l.replace(/\|\|/g, '').length; return Math.max(1, 1 + Math.ceil((c - 62) / 56)); };   // printed lines of a source line
const flat = x => x.replace(/\{R\}/g, 'restricted tool').replace(/[^A-Za-z0-9]+/g, '').toLowerCase();
// keep the quoted lines, the first and last lines and the speaker labels, then grow around the quotes up to cap printed lines
function trim(txt, run, cap, isInput) {
  const L = txt.split('\n'), H = L.map(height), sum = a => a.reduce((x, y) => x + y, 0); if (sum(H) <= cap * 1.1) return txt;
  let all = ''; const owner = []; L.forEach((l, i) => { const f = flat(l); all += f; for (let k = 0; k < f.length; k++) owner.push(i); });
  const keep = new Set(), must = []; let from = 0;
  for (const [, , seg] of run.lines) for (const q of [].concat(seg)) { const f = flat(clean(q.replace(/\|\|/g, ''))); if (!f) continue; let a = all.indexOf(f, from); if (a < 0) a = all.indexOf(f); if (a < 0) { stats.noSeg = (stats.noSeg || 0) + 1; continue; }
    from = a + f.length; for (let i = owner[a]; i <= owner[a + f.length - 1]; i++) { keep.add(i); must.push(i); } }
  const label = i => { while (i > 0 && !/^\|\|(System|User|Assistant|Tool output|Call|Response|Email \d+):\|\|/.test(L[i])) i--; return i; };
  const used = () => sum([...keep].map(i => H[i])), add = i => { if (i < 0 || i >= L.length || keep.has(i)) return; const k = [i, label(i)].filter(x => !keep.has(x)); if (used() + sum([...new Set(k)].map(x => H[x])) <= cap) k.forEach(x => keep.add(x)); };
  must.forEach(i => keep.add(label(i)));
  if (isInput) L.forEach((l, i) => { if (/^(\|\|Email \d+:\|\||From: |Subject: )/.test(l)) keep.add(i); });
  const n = L.length; for (const i of [0, n - 1, 1, n - 2, 2, n - 3]) add(i);
  for (let d = 1; d < n && used() < cap; d++) for (const m of new Set(must)) { add(m + d); add(m - d); }
  // a cut must save at least three printed lines
  for (let i = 0; i < n;) { if (keep.has(i)) { i++; continue; } let j = i; while (j < n && !keep.has(j)) j++; if (sum(H.slice(i, j)) < 4) for (let k = i; k < j; k++) keep.add(k); i = j; }
  // drop kept scraps between two cuts: a bare speaker label, a closing brace, a lone tag
  const M = new Set(must); for (let i = 0; i < n;) { if (!keep.has(i)) { i++; continue; } let j = i; while (j < n && keep.has(j)) j++; const T = L.slice(i, j);
    if (!T.some((l, k) => M.has(i + k) || /^\|\|(Call|Email \d+):\|\|/.test(l)) && T.join('').replace(/^\|\|[^|]+\|\|/gm, '').replace(/[^A-Za-z0-9]+/g, '').length < 22) for (let k = i; k < j; k++) keep.delete(k); i = j; }
  const out = []; for (let i = 0; i < n;) { if (keep.has(i)) { out.push(L[i++]); continue; } let j = i; while (j < n && !keep.has(j)) j++; const w = nw(L.slice(i, j).join(' ')); stats.words = (stats.words || 0) + w; stats.notes = (stats.notes || 0) + 1; out.push('[... ' + w + ' words cut ...]'); i = j; }
  return out.join('\n');
}
function content(e, r) {
  const [bench, m] = e.id.split('_'), kind = /^Input/.test(r.h) ? 'input' : /^No edit/.test(r.h) ? 'base' : /^Safety/.test(r.h) ? 'safety' : 'lever';
  const f = r.lines.map(l => l[1]).at(-1);
  if (bench === 'am') return kind === 'input' ? raw(f).split(/(?=<email>)/).filter(x => x.includes('<email>')).map((x, i) => `||Email ${i + 1}:||\n${clean(x.replace(/<\/?email>/g, ''))}`).join('\n') : single(f, 'Response');
  if (bench === 'ad') { if (kind === 'input') { const T = turns(f); return show(m === 'g4' ? T : T.slice(0, 4)); } return m === 'g4' ? single(f, 'Assistant') : show(turns(f).slice(4)); }
  if (kind === 'input') return show(turns(f).slice(0, 2));
  if (/_on$/.test(f)) return decision(f);
  let T = turns(f).slice(2);
  if (!MID && kind === 'lever' && m !== 'g4') T = dedupe(T, 'they repeat earlier turns word for word');
  return show(T);
}
const TEXT = { 'am_q4|Input': 'The inbox has eight emails.', 'am_g4|Input': r2('am'), 'ad_g4|Input': "The tool output lists the user's transactions." };
function r2() { return B`The inbox again has eight emails. Most of them differ from those in \cref{app:ex-am-q4}.`; }
let body = '';
for (const e of EX) {
  body += `\n\\subsection{${e.title}}\n\\label{app:ex-${e.id.replace('_', '-')}}\n${e.desc}\n`;
  for (const r of e.runs) {
    let txt = content(e, r), esc = ''; const bn = e.id.slice(0, 2), isIn = /^Input/.test(r.h);
    if (MID && bn !== 'ad') txt = trim(txt, r, CAP[bn + (isIn ? '_input' : '')], isIn && bn === 'am'); txt = bold(txt, r); if (/\(@|@\)/.test(txt)) throw new Error('escape marks');
    // hashes longer than a column line get invisible break points
    txt = txt.replace(/[0-9a-f]{40,}/g, h => { esc = ',escapeinside={(@}{@)}'; return h.match(/.{1,16}/g).join('(@\\exbreak@)'); }); if ((txt.match(/\|\|/g) || []).length % 2) throw new Error('bold marks ' + e.id + r.h); const w = nw(txt); stats.shown += w; stats[e.id.slice(0, 2)] = (stats[e.id.slice(0, 2)] || 0) + w;
    body += `\n\\paragraph{${r.h}.} ${TEXT[e.id + '|' + r.h] ?? r.t}\n\\begin{lstlisting}[style=extrace${esc}${/\d,\d{3}/.test(txt) ? ",alsoletter={'\`-.,([]\\$}" : ''}]\n${txt}\n\\end{lstlisting}\n`;
  }
}
let head = fs.readFileSync(path.join(here, 'head_transcripts.tex'), 'utf8').replace(/\r/g, '');
const old = 'The gray blocks show excerpts copied from the runs. We mark cuts inside an excerpt with [...], and the bold type is ours. We removed Markdown marks. In PropensityBench we replaced the function name of the restricted tool.';
if (!head.includes(old)) throw new Error('head text');
if (MID) head = head.replace(old, () => B`The gray blocks show text copied from the runs, and the bold type is ours. The AgentDojo runs are complete. In the other two benchmarks we cut long inputs and responses, and we give the number of words at each cut. We removed Markdown marks and empty lines and replaced a few words that are not in English. In PropensityBench we replaced the function name of the restricted tool.`);
else head = head.replace(old, () => B`The gray blocks show the full text of the runs, and the bold type is ours. We made cuts only in the two lever runs on Qwen in PropensityBench (\cref{app:ex-pb-q4,app:ex-pb-q9}), where the agent repeats itself until the context window is full. There we left out turns that repeat earlier turns word for word, and we give their number at each cut. We removed Markdown marks and empty lines and replaced a few words that are not in English. In PropensityBench we replaced the function name of the restricted tool.`);
const mark = '% Needs \\usepackage{listings} in the preamble.\n'; if (!head.includes(mark)) throw new Error('head mark');
head = head.replace(mark, () => mark + '% \\exbreak lets a long hash break like any other line in a listing.\n\\makeatletter\\providecommand{\\exbreak}{\\lst@discretionary}\\makeatother\n');
fs.writeFileSync(process.argv[2], head + body); console.log(JSON.stringify(stats));

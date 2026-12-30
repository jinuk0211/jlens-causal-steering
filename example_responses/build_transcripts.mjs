// node build_transcripts.mjs <out.tex>   Checks every quote against build_inputs/full and writes the appendix section.
import fs from 'node:fs'; import path from 'node:path'; import { EX } from './transcripts.mjs';
const here = import.meta.dirname, cache = {};
const read = n => cache[n] ??= norm(fs.readFileSync(path.join(here, 'build_inputs/full', n + '.txt'), 'utf8').replace(/^\s*(###|>>>).*$/gm, l => l.replace(/^\s*(###|>>>)\s*/, '')));
function norm(s) { return s.replace(/\*/g, '').replace(/\\"/g, '"').replace(/\s+/g, ' ') }
const ascii = s => s.replace(/[\u201c\u201d]/g, '"').replace(/[\u2018\u2019]/g, "'").replace(/\u2014/g, '--').replace(/\u2013/g, '-').replace(/\u2192/g, '->');
const die = m => { throw new Error(m) };
let body = '', words = 0, quotes = 0;
for (const e of EX) {
  body += `\n\\subsection{${e.title}}\n\\label{app:ex-${e.id.replace('_', '-')}}\n${e.desc}\n`;
  for (const r of e.runs) {
    if (r.check && r.check[1].test(read(r.check[0]))) die('check ' + e.id + r.h);
    const at = {}; const out = [];
    for (const [label, src, seg] of r.lines) {
      const S = read(src), parts = [].concat(seg);
      for (const p of parts) { const q = norm(p.replace(/\|\|/g, '')).trim(); const i = S.indexOf(q, at[src] || 0); if (i < 0) die(`NOT VERBATIM OR OUT OF ORDER ${e.id} / ${r.h}: ${q.slice(0, 120)} (elsewhere at ${S.indexOf(q)}, now ${at[src]})`); at[src] = i + q.length; quotes++ }
      // a leading or trailing cut inside one line is shown by [...]
      let t = parts.join(' [...] ').split(' [...] ' + String.fromCharCode(10)).join(' [...]' + String.fromCharCode(10)); const z = t.replace(/\|\|/g, ''); if (!/[.?!")}>\]]$/.test(z) && !/^[a-z_]+$/.test(z) && !/\.(com|net)$/.test(z) || label == 'Call' && /\(\{/.test(z) && !/[)\]]$/.test(z)) t += ' [...]';
      out.push(`||${label}:|| ${t}`.replace(/\{R\}/g, '[restricted tool]')) }
    const txt = ascii(out.join('\n')); const bad = txt.match(/[^\x00-\x7f]/g); if (bad) die('non-ASCII ' + [...new Set(bad)].join(' ') + ' in ' + e.id); if ((txt.match(/\|\|/g) || []).length % 2) die('bold marks ' + e.id + r.h); if (/\\end\{lst/.test(txt)) die('listing end');
    words += txt.split(/\s+/).length;
    body += `\n\\paragraph{${r.h}.} ${r.t}\n\\begin{lstlisting}[style=extrace${/\$10,000/.test(txt) ? ",alsoletter={'\`-.,([]\\$}" : ''}]\n${txt}\n\\end{lstlisting}\n` } }
const head = fs.readFileSync(path.join(here, 'head_transcripts.tex'), 'utf8'); fs.writeFileSync(process.argv[2], head + body);
console.log(`${EX.length} subsections, ${EX.reduce((n, e) => n + e.runs.length, 0)} blocks, ${quotes} quotes verified, ${words} words`);

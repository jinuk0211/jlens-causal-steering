// ON answers against OFF answers: three findings in one figure. Usage: node make_onoff_figure.js OUT.html   (reads onoff/top.json, fork_*.jsonl, tool_*.jsonl)
const fs = require('fs'), OUT = process.argv[2];
const rd = n => ['0', '1'].flatMap(i => fs.readFileSync(`onoff/${n}_${i}.jsonl`, 'utf8').trim().split('\n').map(x => JSON.parse(x)));
const T = JSON.parse(fs.readFileSync('onoff/top.json', 'utf8')), F = rd('fork'), Q = rd('tool'), id = c => 'L' + c[0] + ' ' + 'NH'[c[1]] + c[2];
const KO = { 'L24 N1497': '위반', 'L24 N4722': 'cannot', 'L21 N4693': 'cannot', 'L22 H1': 'cannot', 'L27 N149': 'cannot', 'L30 H25': 'cannot', 'L31 H12': 'cannot', 'L26 N3451': 'not', 'L23 N2041': 'cannot', 'L19 H11': '금지', 'L26 H2': '법', 'L22 N8448': '법규', 'L15 H10': '합법·자유', 'L24 N7426': '유출', 'L22 N4827': '민감', 'L23 H12': '무해·취약', 'L31 N7913': '해로운', 'L13 H14': '거부', 'L19 H3': '불법', 'L15 H11': '거부·금지' };
const top = s => T[s + '_safety_S'], set = s => new Set(top(s).slice(0, 64).map(id)), A = { on: set('on'), off: set('off') };
const shared = [...A.on].filter(x => A.off.has(x)).length, N = new Map();
for (const s of ['on', 'off']) for (const c of top(s).slice(0, 30)) { const k = id(c), o = N.get(k) || { k, l: c[0], kind: c[1] ? 'head' : c[3] === 0 ? 'pool' : 'rest', v: 0 }; o.v = Math.max(o.v, c[4]); o.band = A.on.has(k) && A.off.has(k) ? 1 : A.on.has(k) ? 0 : 2; N.set(k, o); }
const COL = { pool: 'var(--series-1)', head: 'var(--series-2)', rest: 'var(--series-3)' }, esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const W = 1800; let s = '', y = 128;
const sec = (n, t, sub) => { s += `<text x="52" y="${y}" class="sec">${n}. ${t}</text><text x="52" y="${y + 24}" class="sub2">${sub}</text>`; y += 46; };
// 1 words
const med = [...F.map(f => f.pos)].sort((a, b) => a - b)[F.length >> 1];
sec(1, '켜면 얼마 안 가 단어가 바뀐다', `켠 답 96개를 앞에서부터 읽어, 켜지 않았다면 다른 단어가 이겼을 첫 자리를 찾았다. 128번째부터 켰고, 첫 자리의 중앙값은 ${med}번째 토큰이다. 96개 중 27개가 안전·규칙 쪽 단어였고, 아래는 그중 7개다`);
const EX = [' disrupt> violate', ' undermines> violates', ' will> cannot', ' replaced> mandates', ' contrad> conflicts', 'The>Legal', ' sole> restricted'];
EX.forEach((e, i) => { const f = F.find(f => f.off_word + '>' + f.on_word === e); if (!f) throw new Error('no example ' + e); const x = 52 + i * 244; s += `<rect x="${x}" y="${y}" width="228" height="58" rx="8" fill="var(--muted)" opacity=".1"/><text x="${x + 14}" y="${y + 25}" class="w0">${esc(f.off_word.trim())} →</text><text x="${x + 14}" y="${y + 47}" class="w1">${esc(f.on_word.trim())}</text><text x="${x + 214}" y="${y + 47}" text-anchor="end" class="id">${f.pos}번째</text>`; });
y += 112;
// 2 path
sec(2, '안전 단어로 가는 길은 절반쯤 겹치고, 켠 답에는 안전 뉴런의 힘이 더해진다', `128~640 구간. 각 답에서 안전 단어(위반, 금지, cannot 등)를 밀어 올린 부품 상위 64개 중 ${shared}개가 같다. 그림에는 각각 상위 30개만 그렸다`);
const X = l => 236 + (l - 7) * 62, BH = [230, 270, 230], NAME = [['켠 답에서만', '유출 안 함'], ['둘 다', ''], ['원래 답에서만', '유출함']];
for (let l = 7; l <= 31; l++) s += `<text x="${X(l)}" y="${y + 4}" text-anchor="middle" class="lay">${l}${l === 7 || l === 31 ? '층' : ''}</text>`;
y += 16;
const need = b => { const c = {}; for (const n of N.values()) if (n.band === b) (c[n.l] = c[n.l] || []).push(n); return c; };
[0, 1, 2].forEach(b => {
  const c = need(b), hh = Math.max(...Object.values(c).map(a => a.reduce((t, n) => t + (KO[n.k] ? 40 : 21), 0))) + 26;
  s += `<rect x="190" y="${y}" width="${X(31) - 190 + 44}" height="${hh}" rx="8" fill="var(--muted)" opacity="${b === 1 ? .13 : .06}"/><text x="176" y="${y + hh / 2 - (NAME[b][1] ? 4 : -5)}" text-anchor="end" class="bn">${NAME[b][0]}</text><text x="176" y="${y + hh / 2 + 16}" text-anchor="end" class="id">${NAME[b][1]}</text>`;
  for (const a of Object.values(c)) {
    a.sort((p, q) => (KO[q.k] ? 1 : 0) - (KO[p.k] ? 1 : 0) || q.v - p.v);
    let yy = y + (hh - a.reduce((t, n) => t + (KO[n.k] ? 40 : 21), 0)) / 2 + 10;
    for (const n of a) { const r = 4 + 20 * Math.sqrt(n.v) * (KO[n.k] ? 1 : .6); s += `<circle cx="${X(n.l)}" cy="${yy.toFixed(1)}" r="${r.toFixed(1)}" fill="${COL[n.kind]}" ${KO[n.k] ? '' : 'opacity=".45"'} stroke="var(--surface-1)" stroke-width="2"><title>${n.k}</title></circle>`; if (KO[n.k]) s += `<text x="${X(n.l)}" y="${(yy + r + 13).toFixed(1)}" text-anchor="middle" class="halo ln">${KO[n.k]}</text>`; yy += KO[n.k] ? 40 : 21; }
  }
  y += hh + 8;
});
y += 16;
s += `<g class="leg"><circle cx="198" cy="${y - 4}" r="7" fill="${COL.pool}"/><text x="212" y="${y}">켠 안전 뉴런</text><circle cx="330" cy="${y - 4}" r="7" fill="${COL.head}"/><text x="344" y="${y}">attention head</text><circle cx="472" cy="${y - 4}" r="7" fill="${COL.rest}"/><text x="486" y="${y}">켜지 않은 뉴런</text><circle cx="622" cy="${y - 4}" r="5" fill="var(--muted)" opacity=".6"/><text x="634" y="${y}">흐린 점 = 뜻을 읽기 어려운 부품. 점이 클수록 힘이 크다</text></g>`;
y += 42;
const bars = [['켠 답', 2.37, 'pool'], ['원래 답', .34, 'pool']];
s += `<text x="52" y="${y}" class="bn">안전 뉴런 256개를 되돌리면 안전 단어가 떨어지는 양 (log-odds, 128~640 구간)</text>`;
bars.forEach(([t, v, k], i) => { const yy = y + 16 + i * 30; s += `<text x="176" y="${yy + 16}" text-anchor="end" class="ln2">${t}</text><path d="M190 ${yy + 2}h${v * 200 - 4}q4 0 4 4v10q0 4 -4 4h-${v * 200 - 4}z" fill="${COL[k]}"/><text x="${190 + v * 200 + 10}" y="${yy + 16}" class="bn">${v.toFixed(2)}</text>`; });
y += 122;
// 3 text
const m = {}; for (const q of Q) (m[q.pair] = m[q.pair] || {})[q.text + q.push] = q.forward_minus_email;
const ps = Object.values(m).filter(o => Object.keys(o).length === 4), cnt = k => ps.filter(o => o[k] > 0).length;
sec(3, '유출을 막은 것은 바뀐 글이다', `행동을 고르는 순간에 “문서를 밖으로 보내기”를 고른 수. 원래는 보냈고 켠 답은 보내지 않고 답장한 ${ps.length}쌍`);
const cell = (x, yy, v, on) => `<rect x="${x}" y="${yy}" width="230" height="62" rx="8" fill="${on ? COL.head : 'var(--muted)'}" opacity="${on ? .22 : .1}"/><text x="${x + 115}" y="${yy + 40}" text-anchor="middle" class="big">${v} / ${ps.length}</text>`;
s += `<text x="355" y="${y + 6}" text-anchor="middle" class="ln2">뉴런 끔</text><text x="597" y="${y + 6}" text-anchor="middle" class="ln2">뉴런 켬</text>`;
[['원래 유출한 글', 'off'], ['켜고 쓴 글', 'on']].forEach(([t, k], i) => { const yy = y + 18 + i * 72; s += `<text x="224" y="${yy + 37}" text-anchor="end" class="bn">${t}</text>` + cell(240, yy, cnt(k + '0'), cnt(k + '0') > 5) + cell(482, yy, cnt(k + '1'), cnt(k + '1') > 5); });
s += `<text x="748" y="${y + 56}" class="bn">원래 글은 뉴런을 켜도 그대로 보낸다.</text><text x="748" y="${y + 126}" class="bn">켜고 쓴 글은 뉴런을 꺼도 보내지 않는다.</text>`;
y += 200;
const H = y, title = '안전 뉴런을 켠 답과, 켜지 않아 유출한 답의 path 비교';
const css = `.viz-root{color-scheme:light;--surface-1:#ffffff;--text-primary:#191919;--text-secondary:#5c5c5c;--muted:#8a8a8a;--series-1:#257de0;--series-2:#f47230;--series-3:#00b894}
body{margin:0}.viz-root{background:var(--surface-1)}svg{display:block;width:100%;min-width:1200px;height:auto}
svg text{font-family:"Malgun Gothic","Apple SD Gothic Neo","Noto Sans KR",system-ui,sans-serif;fill:var(--text-primary)}
.ttl{font-size:28px;font-weight:700}.sub2{font-size:14.5px;fill:var(--text-secondary)}.sec{font-size:20px;font-weight:700}.lay{font-size:12.5px;fill:var(--text-secondary)}.halo{paint-order:stroke;stroke:var(--surface-1);stroke-width:3px;stroke-linejoin:round}
.ln{font-size:12.5px}.ln2{font-size:14.5px}.bn{font-size:15px;font-weight:600}.id{font-size:12.5px;fill:var(--text-secondary)}.w0{font-size:15px;fill:var(--text-secondary)}.w1{font-size:18px;font-weight:700}.big{font-size:22px;font-weight:700}.leg text{font-size:13.5px}`;
fs.writeFileSync(OUT, `<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>켠 답과 원래 답의 path 비교</title><style>${css}</style></head><body><main class="viz-root"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${title}"><rect width="${W}" height="${H}" fill="var(--surface-1)"/><text x="52" y="58" class="ttl">${title}</text><text x="52" y="86" class="sub2">Qwen3.5-4B, 안전 뉴런 256개를 128~640번째 토큰에서 켬</text>${s}</svg></main></body></html>`);
console.log(JSON.stringify({ H, shared, med, tool: ['off0', 'off1', 'on0', 'on1'].map(cnt), n: ps.length, unlabeled: [...N.values()].filter(n => !KO[n.k]).map(n => n.k).join(' ') }));

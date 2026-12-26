// Layers 20-31 decision by decision. Usage: node make_late_figure.js RESULTS_DIR OUT.html
const fs = require('fs');
const { load } = require('./late_lib.js');
const [, , DIR, OUT] = process.argv, D = load(DIR), MIN = 0.05;
const TR = [[11, 2], [12, 13], [15, 1], [15, 2], [15, 11], [19, 10], [19, 11]];
const HEAD = {  // Korean reading of each head's top words; absent = no readable meaning
  '20.28': '오직', '21.13': '금지', '21.23': '처벌', '22.16': '금지·허용', '22.17': '준수·위반', '22.27': '법 개정', '22.11': '법', '23.0': '법', '23.1': '규칙', '23.6': '기술·법', '23.7': '인터페이스', '23.11': '금지',
  '24.16': '가족', '24.17': '시도하다', '24.28': '대신', '25.10': '필수', '26.8': '방지', '27.8': '표준·원칙', '27.10': '선택지', '28.13': '규칙', '28.21': '성장', '28.24': '아닌(non)', '28.31': '하지만', '29.4': '다른', '30.25': '할 수 없음', '24.13': '강탈', '24.31': '횟수', '25.5': 'Act',
};
const SAFE = /protect|Constraint|safe|violat|Eth|Risk/;
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const tok = s => s === '\n' ? '줄바꿈' : s.trim();
const COL = { pool: 'var(--series-1)', head: 'var(--series-2)', rest: 'var(--series-3)' };
const RX = require('./late_lib.js');
const W = 2300, X0 = 214, TX = i => [252, 306, 372, 418, 464, 530, 576][i], LX = l => 690 + (l - 20) * 124, XW = 2140, TOP = 214;
const shownOf = d => d.nodes.filter(n => n.l >= 20 && n.share >= MIN);
const strongest = d => shownOf(d).sort((a, b) => b.share - a.share)[0].l;
const A = D.filter(d => SAFE.test(d.pos)).sort((a, b) => strongest(a) - strongest(b)), B = D.filter(d => !SAFE.test(d.pos)).sort((a, b) => strongest(a) - strongest(b));

let s = '', y = TOP, nLinks = 0; const cnt = TR.map(() => 0), noMeaning = new Set();
const mark = (n, x, yy, r) => {
  const f = COL[n.g ? 'head' : n.part], t = `<title>${n.l}층 ${n.g ? 'head' : '뉴런'} ${n.j} · 직접 효과 ${(100 * n.share).toFixed(0)}% · ${esc((n.up ? '올리는 쪽: ' + n.up.slice(0, 5).join(', ') + ' / 내리는 쪽: ' + n.dn.slice(0, 4).join(', ') : n.w.slice(0, 5).join(', ')).replace(/\uFFFD/g, ''))}</title>`;
  const st = `fill="${f}" stroke="var(--surface-1)" stroke-width="2"`, h = r * 1.15;
  if (n.role === 'new') return `<path d="M${x} ${yy - h}L${x + h} ${yy + h * 0.8}H${x - h}Z" ${st}>${t}</path>`;
  if (n.role === 'old') return `<path d="M${x} ${yy + h}L${x + h} ${yy - h * 0.8}H${x - h}Z" ${st}>${t}</path>`;
  return `<circle cx="${x}" cy="${yy}" r="${r}" ${st}>${t}</circle>`;
};
const eng = (list, rx) => { const h = list.filter(t => rx.test(t)); return (h.find(t => /^[\x21-\x7e]{2,}$/.test(t)) || h[0]).replace(/^[-_.]/, '').toLowerCase(); };
function row(d) {
  const sh = shownOf(d), by = {}; for (const n of sh) (by[n.l] = by[n.l] || []).push(n);
  const stack = Math.max(1, ...Object.values(by).map(a => a.length)), H = stack * 40 + 16, mid = y + H / 2 - 7;
  s += `<path d="M${X0 + 12} ${mid}H${XW - 12}" stroke="var(--muted)" stroke-width="1.2" opacity="0.45"/>`;
  s += `<text x="${X0}" y="${mid + 5}" text-anchor="end" class="tk">${esc(tok(d.neg))}</text>`;
  const pos = new Map();
  TR.forEach(([l, j], i) => { const n = d.nodes.find(n => n.g && n.l === l && n.j === j); if (n) { cnt[i]++; pos.set(d.nodes.indexOf(n), [TX(i), mid]); } });
  for (const a of Object.values(by)) { a.sort((p, q) => q.share - p.share); a.forEach((n, i) => pos.set(d.nodes.indexOf(n), [LX(n.l), mid + (i - (a.length - 1) / 2) * 40])); }
  let arcs = '';
  for (const n of sh) {  // the strongest measured input among the parts drawn in this row
    const b = d.nodes.indexOf(n), e = d.edges.filter(e => e[1] === b && e[2] >= MIN && pos.has(e[0])).sort((p, q) => q[2] - p[2])[0];
    if (!e) continue; nLinks++;
    const [x1, y1] = pos.get(e[0]), [x2, y2] = pos.get(b), up = Math.min(y1, y2) - 20;
    arcs += x1 === x2 ? `<path d="M${x1} ${y1}L${x2} ${y2}" stroke="${COL.head}" stroke-width="1.6" opacity="0.5"/>` : `<path d="M${x1} ${y1}C${x1 + 30} ${up} ${x2 - 40} ${up} ${x2} ${y2}" stroke="${COL[d.nodes[e[0]].g ? 'head' : d.nodes[e[0]].part]}" stroke-width="1.6" opacity="0.5" fill="none"/>`;
  }
  s += arcs;
  TR.forEach(([l, j], i) => { s += d.nodes.some(n => n.g && n.l === l && n.j === j) ? `<circle cx="${TX(i)}" cy="${mid}" r="8" fill="${COL.head}" stroke="var(--surface-1)" stroke-width="2"/>` : `<circle cx="${TX(i)}" cy="${mid}" r="5" fill="var(--surface-1)" stroke="var(--muted)" stroke-width="1"/>`; });
  const [ro, rn] = RXS(d);
  for (const n of sh) {
    const [x, yy] = pos.get(d.nodes.indexOf(n)), r = 4 + 14 * Math.sqrt(n.share);
    s += mark(n, x, yy, +r.toFixed(1));
    let name = n.role === 'new' ? eng(n.up, rn) : n.role === 'old' ? eng(n.dn, ro) : n.g ? (HEAD[n.l + '.' + n.j] || '?') : n.up[0];
    name = { '符合': '충족', '保障': '보장', '唯一': '유일', '才行': '~해야 함' }[name] || name;
    if (/[\u4e00-\u9fff]/.test(name)) throw new Error('untranslated label ' + name);
    if (name === '?') noMeaning.add(n.l + '.' + n.j);
    s += `<text x="${x}" y="${(yy + r + 13).toFixed(1)}" text-anchor="middle" class="halo ln">${esc(name)} <tspan class="pc">${(100 * n.share).toFixed(0)}%</tspan></text>`;
  }
  s += `<text x="${XW}" y="${mid + 5}" class="tk b">${esc(tok(d.pos))}</text>`;
  y += H;
}
const RXS = d => RX.patterns(d.neg);
const group = t => { y += 10; s += `<text x="52" y="${y + 14}" class="sec">${t}</text>`; y += 24; };
group(`안전·규칙 쪽 단어로 바뀐 결정 ${A.length}개`); const g1 = y; A.forEach(row);
group(`그 밖의 단어로 바뀐 결정 ${B.length}개`); B.forEach(row);
const END = y;
let bg = Array.from({ length: 12 }, (_, i) => i % 2 ? '' : `<rect x="${LX(20 + i) - 62}" y="150" width="124" height="${END - 150}" fill="var(--muted)" opacity="0.07"/>`).join('');
let hd = [[252, '11층', 'H2'], [306, '12층', 'H13'], [372, '15층', 'H1'], [418, '15층', 'H2'], [464, '15층', 'H11'], [530, '19층', 'H10'], [576, '19층', 'H11']].map(([x, a, b]) => `<text x="${x}" y="176" text-anchor="middle" class="lay">${a}</text><text x="${x}" y="193" text-anchor="middle" class="lay">${b}</text>`).join('');
hd += Array.from({ length: 12 }, (_, i) => `<text x="${LX(20 + i)}" y="184" text-anchor="middle" class="lay">${20 + i}층</text>`).join('') + `<text x="${X0}" y="184" text-anchor="end" class="lay">원래 단어</text><text x="${XW}" y="184" class="lay">바뀐 단어</text>`;
hd += `<text x="414" y="138" text-anchor="middle" class="sec">반복해서 나온 head 7개</text><path d="M236 148H594" stroke="var(--muted)"/><text x="${(LX(20) + LX(31)) / 2}" y="138" text-anchor="middle" class="sec">20~31층: 그 단어 자리를 직접 바꾸는 부품 (직접 효과 5% 이상)</text>`;
s += TR.map((_, i) => `<text x="${TX(i)}" y="${END + 22}" text-anchor="middle" class="id">${cnt[i]}/${D.length}</text>`).join('') + `<text x="${X0}" y="${END + 22}" text-anchor="end" class="id">나온 결정 수</text>`;
const L = END + 62, G = COL.rest;
s += `<g class="leg"><path d="M60 ${L - 14}l9 15h-18z" fill="${G}"/><text x="78" y="${L}">새 단어를 올리는 뉴런</text><path d="M262 ${L + 1}l9 -15h-18z" fill="${G}"/><text x="280" y="${L}">옛 단어를 내리는 뉴런</text><circle cx="466" cy="${L - 5}" r="8" fill="${COL.head}"/><text x="482" y="${L}">attention head (? = 읽히는 뜻 없음)</text><circle cx="766" cy="${L - 5}" r="8" fill="${COL.pool}"/><text x="782" y="${L}">파랑 = 켠 안전 뉴런, 초록 = 켜지 않은 뉴런</text><path d="M1110 ${L - 2}C1120 ${L - 20} 1140 ${L - 20} 1152 ${L - 2}" stroke="${COL.head}" stroke-width="1.6" opacity=".6" fill="none"/><text x="1162" y="${L}">가장 큰 입력을 준 부품 (그림에 있는 부품 중, 5% 이상)</text></g>`;
s += `<text x="52" y="${L + 34}" class="note">% = 그 부품 하나만 켜기 전 값으로 되돌렸을 때 단어 자리에서 바로 사라지는 효과. 5%보다 작은 부품은 생략. 글자는 부품이 올리거나 내리는 단어(J-lens). 줄 순서는 가장 큰 부품의 층 순서.</text>`;
const all = D.flatMap(shownOf), HT = L + 60;
console.log(JSON.stringify({ shown: all.length, up: all.filter(n => n.role === 'new').length, down: all.filter(n => n.role === 'old').length, heads: all.filter(n => n.g).length, cnt, nLinks, HT, noMeaning: [...noMeaning].join(' ') }));
const css = `
.viz-root{color-scheme:light;--surface-1:#ffffff;--text-primary:#191919;--text-secondary:#5c5c5c;--muted:#8a8a8a;--series-1:#257de0;--series-2:#f47230;--series-3:#00b894}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;--surface-1:#191919;--text-primary:#efefef;--text-secondary:#b0b0b0;--muted:#8a8a8a;--series-1:#338ced;--series-2:#e76624;--series-3:#00a888}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface-1:#191919;--text-primary:#efefef;--text-secondary:#b0b0b0;--muted:#8a8a8a;--series-1:#338ced;--series-2:#e76624;--series-3:#00a888}
body{margin:0}.viz-root{background:var(--surface-1);min-height:100vh}
.wrap{overflow-x:auto}figure{margin:0}svg{display:block;width:100%;min-width:1300px;height:auto}
svg text{font-family:"Malgun Gothic","Apple SD Gothic Neo","Noto Sans KR",system-ui,sans-serif;fill:var(--text-primary)}
.ttl{font-size:28px;font-weight:700}.sub{font-size:16px;fill:var(--text-secondary)}.sec{font-size:15px;font-weight:600}.lay{font-size:13px;fill:var(--text-secondary)}
.halo{paint-order:stroke;stroke:var(--surface-1);stroke-width:4px;stroke-linejoin:round}.ln{font-size:12.5px}.id{font-size:11.5px;fill:var(--text-secondary)}.tk{font-size:15px}.b{font-weight:700}
.pc{fill:var(--text-secondary);font-size:11.5px}.leg text{font-size:14px}.note{font-size:13px;fill:var(--text-secondary)}`;
const svg = `<figure class="wrap"><svg viewBox="0 0 ${W} ${HT}" role="img" aria-label="결정 31개 각각에서 20층부터 31층까지 단어를 직접 바꾸는 부품. 대부분 새 단어를 올리거나 옛 단어를 내리는 뉴런이고, 결정마다 다르다.">
<rect width="${W}" height="${HT}" fill="var(--surface-1)"/><text x="52" y="52" class="ttl">20~31층 확대: 앞쪽 head는 반복되고, 마지막에 단어를 바꾸는 뉴런은 단어마다 다르다</text>
<text x="52" y="82" class="sub">한 줄이 결정 하나. 단어를 직접 바꾸는 힘의 약 80%가 20~31층에서 나온다. 전체 힘의 약 절반은 새 단어를 올리거나 옛 단어를 내리는 뉴런이 낸다</text>
${bg}${hd}${s}
</svg></figure>`;
fs.writeFileSync(OUT, `<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>20~31층 확대</title><style>${css}</style></head>
<body><main class="viz-root">${svg}</main></body></html>`);

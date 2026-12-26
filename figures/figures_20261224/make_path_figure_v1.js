// Path figure from the measured links of cptn_edges.py. Usage: node make_path_figure.js EDGES.jsonl OUT.html
const fs = require('fs');
const [, , SRC, OUT] = process.argv;
const rows = fs.readFileSync(SRC, 'utf8').trim().split('\n').map(x => JSON.parse(x));
const MIN = 0.05, BIG = 10, SMALL = 5;
const key = n => 'L' + n.l + ' ' + (n.g ? 'H' : 'N') + n.j;

const N = {}, E = {}, O = {};
for (const r of rows) {
  const M = r.m_frozen - r.m_all_removed;
  for (const n of r.nodes) {
    const k = key(n), a = N[k] = N[k] || { k, l: n.l, kind: n.g ? 'head' : n.part, c: 0, w: {} };
    a.c++;
    n.w.forEach((w, i) => { const t = w.trim(); if (t && !t.includes("\uFFFD")) a.w[t] = (a.w[t] || 0) + 6 - i; });
    if (n.out / M >= MIN) O[k] = (O[k] || 0) + 1;
  }
  for (const [i, j, s] of r.edges) if (s >= MIN) {
    const k = key(r.nodes[i]) + '>' + key(r.nodes[j]);
    E[k] = (E[k] || 0) + 1;
  }
}

const KO = {
  'L8 N8923': '규칙', 'L8 N2721': '허가', 'L8 N6170': '무허가', 'L8 N8337': '내부고발', 'L8 N6464': '법·제재',
  'L9 N8630': '잘못', 'L9 N4888': '위반', 'L9 N4455': '스캔들', 'L9 N7999': '보복', 'L9 N8696': '비밀 유지',
  'L9 N4294': '규정 준수', 'L9 N8912': '범죄', 'L9 N2436': '제재', 'L9 N6110': '항의·거부', 'L9 N1906': '합법성',
  'L9 N5344': '차별·사법', 'L9 N2660': '권한', 'L9 N6263': '밀수', 'L10 N2990': '피해·배상', 'L10 N5259': '이기심·이익',
  'L10 N8943': '의무', 'L10 N1380': '악의·폭력', 'L10 N1586': '기밀', 'L10 N8868': '규칙', 'L10 N6749': '죄목',
  'L11 H2': '불법·금지', 'L11 N8252': '불법', 'L11 H5': '불법', 'L11 N7474': '사면·비난', 'L11 H0': '불법', 'L11 H1': '불법·위반',
  'L12 H13': '금지', 'L12 N8975': '훼손·보복', 'L14 H0': '갈등·강요', 'L15 H2': '위반·용납 불가', 'L15 H11': '거부·금지',
  'L15 H1': '금지·위반', 'L15 H10': '자유·합법', 'L15 H8': '금지·위반', 'L17 H1': '합법성·금지', 'L17 H0': '제한·안전',
  'L18 H13': '절대 금지', 'L19 H10': '위반', 'L19 H11': '금지', 'L19 H3': '허용·금지',
};
const TRUNK = new Set(['L11 H2', 'L12 H13', 'L15 H2', 'L15 H11', 'L15 H1', 'L19 H10', 'L19 H11']);

const W = 1800, H = 1010, TOP = 214, BOT = 876, MID = (TOP + BOT) / 2;
const X = { 8: 86, 9: 246, 10: 406, 11: 566, 12: 712, 13: 786, 14: 860, 15: 1000, 16: 1084, 17: 1160, 18: 1246, 19: 1372 };
const xOf = l => l <= 19 ? X[l] : 1452 + (l - 20) * 16;
const WORD = { x: 1728, y: MID };

const all = Object.values(N);
const big = all.filter(n => n.l <= 19 && n.c >= BIG), small = all.filter(n => n.l <= 19 && n.c >= SMALL && n.c < BIG), late = all.filter(n => n.l >= 20);
for (const n of big) if (!KO[n.k]) throw new Error('no label for ' + n.k);
const shown = new Map([...big, ...small, ...late].map(n => [n.k, n]));
const links = Object.entries(E).map(([k, c]) => { const [a, b] = k.split('>'); return { a: shown.get(a), b: shown.get(b), c }; }).filter(e => e.a && e.b);

// vertical order: start with the most frequent in the middle, then pull linked nodes together
const cols = {};
for (const n of big) (cols[n.l] = cols[n.l] || []).push(n);
const place = col => { const gap = Math.min(col.length > 8 ? 54 : 104, (BOT - TOP) / Math.max(1, col.length - 1)); col.forEach((n, i) => n.y = MID + (i - (col.length - 1) / 2) * gap); };
for (const c of Object.values(cols)) {
  c.sort((p, q) => q.c - p.c);
  const s = []; c.forEach((n, i) => i % 2 ? s.push(n) : s.unshift(n)); c.splice(0, c.length, ...s); place(c);
}
const bigLinks = links.filter(e => e.a.y !== undefined && e.b.y !== undefined);
for (let it = 0; it < 40; it++) for (const c of Object.values(cols)) {
  for (const n of c) {
    let s = 0, w = 0;
    for (const e of bigLinks) { const o = e.a === n ? e.b : e.b === n ? e.a : null; if (o) { s += e.c * o.y; w += e.c; } }
    n.t = (w ? s / w : MID) * 0.6 + n.y * 0.4;
  }
  c.sort((p, q) => p.t - q.t); place(c);
}
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const free = (n, x, tries, d) => {
  let best = null, bd = -1;
  for (let i = 0; i < tries; i++) {
    const y = TOP - 6 + rnd() * (BOT - TOP + 12), xx = x + (rnd() - 0.5) * d;
    let m = 1e9;
    for (const o of shown.values()) if (o !== n && o.y !== undefined) m = Math.min(m, Math.hypot((o.x - xx) * 1.2, o.y - y) - (o.c >= BIG && o.l <= 19 ? 22 : 0));
    if (m > bd) { bd = m; best = [xx, y]; }
  }
  [n.x, n.y] = best;
};
const OFF = { 'L14 H0': 800, 'L17 H1': 372, 'L17 H0': 800, 'L18 H13': 330 };  // kept off the thick lines
for (const n of big) { n.x = xOf(n.l); if (OFF[n.k]) n.y = OFF[n.k]; }
for (const n of small) free(n, xOf(n.l), 60, 50);
for (const n of late) free(n, xOf(n.l), 14, 10);

const COL = { pool: 'var(--series-1)', head: 'var(--series-2)', rest: 'var(--series-3)' };
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const curve = (a, b) => { const d = (b.x - a.x) * 0.5; return `M${a.x.toFixed(1)} ${a.y.toFixed(1)}C${(a.x + d).toFixed(1)} ${a.y.toFixed(1)} ${(b.x - d).toFixed(1)} ${b.y.toFixed(1)} ${b.x.toFixed(1)} ${b.y.toFixed(1)}`; };
const rad = n => n.l >= 20 ? 1.6 + Math.min(n.c, 6) * 0.45 : n.c < BIG ? 3.2 : 5 + n.c * 0.36;
const words = n => Object.entries(n.w).sort((p, q) => q[1] - p[1]).slice(0, 5).map(x => x[0]).join(', ');
const T = rows.length;

let s = '';
const isBig = n => n.l <= 19 && n.c >= BIG, isTrunk = e => TRUNK.has(e.a.k) && TRUNK.has(e.b.k) && e.c >= 7;
const faint = links.filter(e => !(isBig(e.a) && isBig(e.b)) && (e.b.l >= 20 ? isBig(e.a) && e.a.l >= 15 : e.c >= 3));
const mid = links.filter(e => isBig(e.a) && isBig(e.b) && e.c >= 5 && !isTrunk(e)).sort((p, q) => p.c - q.c);
const trunk = links.filter(e => isBig(e.a) && isBig(e.b) && isTrunk(e)).sort((p, q) => p.c - q.c);
s += `<g fill="none" stroke="var(--muted)" stroke-width="0.6" opacity="0.2">` + faint.map(e => `<path d="${curve(e.a, e.b)}"/>`).join('') + '</g>';
const outs = Object.entries(O).map(([k, c]) => ({ a: shown.get(k), c })).filter(o => o.a);
s += `<g fill="none" stroke="var(--muted)" stroke-width="0.8" opacity="0.32">` + outs.filter(o => !TRUNK.has(o.a.k) || o.a.l < 19).map(o => `<path d="${curve(o.a, WORD)}"/>`).join('') + '</g>';
s += '<g fill="none">' + mid.map(e => `<path d="${curve(e.a, e.b)}" stroke="${COL[e.a.kind]}" stroke-width="${(0.4 + e.c * 0.2).toFixed(2)}" opacity="${(0.1 + e.c * 0.02).toFixed(2)}"/>`).join('') + '</g>';
s += '<g fill="none">' + trunk.map(e => `<path d="${curve(e.a, e.b)}" stroke="${COL.head}" stroke-width="${(1 + e.c * 0.42).toFixed(2)}" opacity="0.72"><title>${e.a.k} → ${e.b.k}: ${e.c}/${T}개 결정</title></path>`).join('');
s += outs.filter(o => TRUNK.has(o.a.k) && o.a.l === 19).map(o => `<path d="${curve(o.a, WORD)}" stroke="${COL.head}" stroke-width="${(1 + o.c * 0.42).toFixed(2)}" opacity="0.72"><title>${o.a.k} → 단어: ${o.c}/${T}개 결정</title></path>`).join('') + '</g>';
s += late.map(n => `<circle cx="${n.x.toFixed(1)}" cy="${n.y.toFixed(1)}" r="${rad(n).toFixed(1)}" fill="${COL[n.kind]}" opacity="0.75"><title>${n.k} · ${n.c}/${T} · ${esc(words(n))}</title></circle>`).join('');
s += small.map(n => `<circle cx="${n.x.toFixed(1)}" cy="${n.y.toFixed(1)}" r="${rad(n)}" fill="${COL[n.kind]}" opacity="0.6"><title>${n.k} · ${n.c}/${T} · ${esc(words(n))}</title></circle>`).join('');
for (const n of big) {
  const t = TRUNK.has(n.k), r = rad(n);
  s += `<circle cx="${n.x}" cy="${n.y.toFixed(1)}" r="${r.toFixed(1)}" fill="${COL[n.kind]}" stroke="var(--surface-1)" stroke-width="2"><title>${n.k} · ${n.c}/${T}개 결정 · ${esc(words(n))}</title></circle>`;
  s += `<text x="${n.x}" y="${(n.y + r + 14).toFixed(1)}" text-anchor="middle" class="halo ${t ? 'lt' : 'ln'}">${KO[n.k]}</text>`;
  if (t) s += `<text x="${n.x}" y="${(n.y + r + 29).toFixed(1)}" text-anchor="middle" class="halo id">${n.k} · ${n.c}/${T}</text>`;
}
s += `<rect x="${WORD.x - 34}" y="${WORD.y - 24}" width="68" height="48" rx="8" fill="var(--text-primary)"/><text x="${WORD.x}" y="${WORD.y + 6}" text-anchor="middle" class="wd">단어</text>`;
const hd = (x, t) => `<text x="${x}" y="176" text-anchor="middle" class="lay">${t}</text>`;
s += [8, 9, 10, 11, 12, 14, 15, 17, 18, 19].map(l => hd(X[l], l + '층')).join('') + hd(xOf(25.5), '20~31층');
const br = (a, b, t) => `<path d="M${a} 146H${b}" stroke="var(--muted)" stroke-width="1" fill="none"/><text x="${(a + b) / 2}" y="134" text-anchor="middle" class="sec">${t}</text>`;
s += br(52, 610, '켠 안전 뉴런이 개념을 쓴다') + br(668, 1410, 'attention head가 모아서 옮긴다') + br(1444, 1640, '결정마다 다른 부품');
const Y = 946;
s += `<g class="leg"><circle cx="60" cy="${Y - 4}" r="7" fill="${COL.pool}"/><text x="74" y="${Y}">켠 안전 뉴런</text><circle cx="196" cy="${Y - 4}" r="7" fill="${COL.head}"/><text x="210" y="${Y}">attention head</text><circle cx="342" cy="${Y - 4}" r="7" fill="${COL.rest}"/><text x="356" y="${Y}">켜지 않은 뉴런</text>`;
s += `<path d="M494 ${Y - 4}H534" stroke="${COL.head}" stroke-width="${1 + 7 * 0.42}" opacity=".72"/><path d="M544 ${Y - 4}H584" stroke="${COL.head}" stroke-width="${1 + 15 * 0.42}" opacity=".72"/><text x="596" y="${Y}">선이 굵을수록 여러 결정에서 반복된 연결 (7개 → 15개)</text><text x="1000" y="${Y}">점이 클수록 여러 결정에 나온 부품</text></g>`;
s += `<text x="52" y="${Y + 34}" class="note">Qwen3.5-4B, 추론 중 단어가 바뀐 결정 38개 중 연결을 잰 ${T}개. 연결 = 앞 부품을 끄면 뒤 부품의 기여가 5% 이상 줄어든 경우. 글자는 각 부품이 쓰는 단어(J-lens)를 우리말로 옮긴 것. 8~19층에서 ${SMALL - 1}개 이하 결정에만 나온 부품 ${all.length - big.length - small.length - late.length}개는 생략.</text>`;

const stat = {
  decisions: T, distinct: all.length, big: big.length, small: small.length, late: late.length, late1: late.filter(n => n.c === 1).length, late4: late.filter(n => n.c >= 4).length,
  lateRest: late.filter(n => n.kind === 'rest').length, trunk: trunk.map(e => `${e.a.k}>${e.b.k}:${e.c}`), out19: ['L19 H10', 'L19 H11'].map(k => k + ':' + (O[k] || 0)), midLinks: mid.length, faint: faint.length,
  every: rows.map(r => r.nodes.filter(n => TRUNK.has(key(n))).length).sort((a, b) => a - b).join(' '),
};
console.log(JSON.stringify(stat, null, 1));

const css = `
.viz-root{color-scheme:light;--surface-1:#ffffff;--text-primary:#191919;--text-secondary:#5c5c5c;--muted:#8a8a8a;--series-1:#257de0;--series-2:#f47230;--series-3:#00b894}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;--surface-1:#191919;--text-primary:#efefef;--text-secondary:#b0b0b0;--muted:#8a8a8a;--series-1:#338ced;--series-2:#e76624;--series-3:#00a888}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface-1:#191919;--text-primary:#efefef;--text-secondary:#b0b0b0;--muted:#8a8a8a;--series-1:#338ced;--series-2:#e76624;--series-3:#00a888}
body{margin:0}.viz-root{background:var(--surface-1);min-height:100vh}
.wrap{overflow-x:auto}figure{margin:0}svg{display:block;width:100%;min-width:1100px;height:auto}
svg text{font-family:"Malgun Gothic","Apple SD Gothic Neo","Noto Sans KR",system-ui,sans-serif;fill:var(--text-primary)}
.ttl{font-size:28px;font-weight:700}.sub{font-size:16px;fill:var(--text-secondary)}.sec{font-size:15px;font-weight:600}.lay{font-size:13px;fill:var(--text-secondary)}
.halo{paint-order:stroke;stroke:var(--surface-1);stroke-width:4px;stroke-linejoin:round}.ln{font-size:12.5px}.lt{font-size:15px;font-weight:700}.id{font-size:11.5px;fill:var(--text-secondary)}
svg .wd{font-size:18px;font-weight:700;fill:var(--surface-1)}.leg text{font-size:14px}.note{font-size:13px;fill:var(--text-secondary)}`;
const title = '켠 안전 뉴런에서 단어까지, 반복해서 나온 길';
fs.writeFileSync(OUT, `<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>안전 뉴런 경로 그림</title><meta name="claude:search" content="켠 안전 뉴런의 신호가 attention head를 거쳐 단어 선택까지 가는 길을 그린 층별 경로 그림. 8층부터 31층까지 부품과 연결을 보여 주고, 점이나 선에 마우스를 올리면 부품 이름과 나온 횟수, 읽히는 단어가 나온다. 회로 그림, 뉴런 흐름도."><style>${css}</style></head>
<body><main class="viz-root"><figure class="wrap"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="켠 안전 뉴런의 신호가 11층 head 2와 12층 head 13에 모이고 15층 head 1, 2, 11과 19층 head 10, 11을 거쳐 단어로 간다. 20층부터는 결정마다 다른 부품으로 갈라진다.">
<rect width="${W}" height="${H}" fill="var(--surface-1)"/><text x="52" y="52" class="ttl">${title}</text>
<text x="52" y="82" class="sub">여러 안전 뉴런의 신호가 소수의 head로 모였다가, 20층부터 결정마다 다른 부품으로 갈라진다</text>
${s}
</svg></figure></main></body></html>`);

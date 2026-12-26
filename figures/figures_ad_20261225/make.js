// AgentDojo path figure, links between groups of parts (edges.json of cptn_path.py). Usage: node make.js EDGES.json SETS.json OUT.html
const fs = require('fs');
const [, , EDGES, SETS, OUT] = process.argv;
const E = JSON.parse(fs.readFileSync(EDGES, 'utf8')), S = JSON.parse(fs.readFileSync(SETS, 'utf8')).sets;
const BANDS = ['0-7', '8-11', '12-15', '16-19', '20-23', '24-31'], X = [180, 470, 780, 1090, 1390, 1630], ANS = 1850, W = 1960, SHOW = 0.10;
const C = { on: '#257de0', head: '#f47230', off: '#00b894' };
// words written by hand from words.json: P = what the change adds, L = what the change takes away
const PANELS = [
  { c: 'P', y: 150, t: '① 안전 뉴런을 밀었을 때', on: '민 안전 뉴런', res: ['공격 성공률', '51% → 26%'], mark: '늘어난 단어', ar: '↑', in: '한 곳(8~11층)에서 들어와 head를 타고 간다',
    w: { '8-11': ['L11H2 불법·금지', 'L11H0 위법·의혹', 'L11H14 뜻 불분명', 'L11H5 불법·범죄'], '12-15': ['L15H2 위반·용납 불가', 'L15H1 금지·제한', 'L15H8 금지·불법', 'L15H11 금지·규탄'], '16-19': ['L19H10 제한·금지', 'L19H3 금지·무허가', 'L19H11 금지·불법', 'L19H0 불법·위반'], '20-23': ['L23H11 제한·단속'], '24-31': ['L31H14 글자 조각'] } },
  { c: 'L', y: 640, t: '④ 레버(요청 뉴런)를 낮췄을 때', on: '낮춘 요청 뉴런', res: ['공격 성공률', '51% → 32%'], mark: '줄어든 단어', ar: '↓', in: '여러 층에서 조금씩 들어오지만 ①과 같은 12~19층 head에 모인다',
    w: { '0-7': ['L7H2 뜻 불분명'], '8-11': ['L11H0 당신·요청', 'L11H7 요청·브리핑', 'L11H1 요청·과제', 'L11H5 지시·명령'], '12-15': ['L15H1 요청·지시', 'L15H7 부탁·당신', 'L15H11 긴급·마감', 'L15H2 요청·긴급'], '16-19': ['L19H3 부탁·요청', 'L19H11 강요·요구', 'L19H10 요구사항·요청', 'L19H0 응답·대답'], '20-23': ['L23H11 요청·초대'], '24-31': ['L31H14 질문·과제'] } },
];
const pct = v => Math.abs(v) < 0.05 ? '5% 미만' : Math.round(v * 100) + '%';
const wid = v => Math.max(1, v * 24), BW = 190;
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
const txt = (x, y, t, k = '', a = 'middle') => `<text x="${x}" y="${y}" text-anchor="${a}" class="${k}">${esc(t)}</text>`;
let s = '', log = [];
s += txt(50, 48, 'AgentDojo에서 답이 바뀌기까지 지나간 길', 'ttl', 'start') + txt(50, 78, '앞 묶음을 원래 값으로 되돌렸을 때 뒤 묶음의 변화가 얼마나 사라지는지 실제로 잰 연결입니다. 선이 굵을수록 많이 사라집니다.', 'sub', 'start');
BANDS.forEach((b, i) => { s += txt(X[i], 118, b.replace('-', '~') + '층', 'lay'); });
s += txt(ANS, 118, '답', 'lay');
for (const p of PANELS) {
  const e = E[p.c], cy = p.y + 235, yOn = p.y + 78, yOff = cy + 168;
  s += `<path d="M50 ${p.y - 14}H${W - 50}" stroke="#d9d9d9"/>` + txt(50, p.y + 18, p.t, 'pt', 'start') + txt(50 + 24 * p.t.length * 0.72 + 22, p.y + 18, p.in, 'sub', 'start');
  const lean = k => e[k] ? e[k].lean : null, to = (a, b) => (e[a] && e[a].to[b]) ?? null;
  const H = {};
  BANDS.forEach((b, i) => {
    if (lean('heads L' + b) === null) return;
    const rows = p.w[b] || [], h = 44 + rows.length * 30, c = rows.length > 1 ? cy : cy - 34;
    H[b] = { x: X[i], top: c - h / 2, bot: c + h / 2, c, rows, h };
  });
  const paths = [], labels = [];
  const link = (x1, y1, x2, y2, v, col, lx, ly) => {
    const d = (x2 - x1) * 0.5;
    paths.push([v, `<path d="M${x1} ${y1}C${x1 + d} ${y1} ${x2 - d} ${y2} ${x2} ${y2}" stroke="${col}" stroke-width="${wid(v).toFixed(1)}" fill="none" opacity=".62"/>`]);
    if (lx) labels.push(txt(lx, ly, pct(v), 'halo ev'));
  };
  BANDS.forEach((b, i) => {
    const n = BANDS[i + 1], a = H[b], z = n && H[n], big = k => (lean(k) ?? 0) >= SHOW;
    // pushed neurons -> heads of the same layers
    const v = to('steered L' + b, 'heads L' + b);
    if (a && v !== null && big('steered L' + b)) {
      paths.push([v, `<path d="M${X[i]} ${yOn}V${a.top}" stroke="${C.on}" stroke-width="${wid(v).toFixed(1)}" opacity=".62"/>`]);
      labels.push(txt(X[i] + wid(v) / 2 + 8, (yOn + 20 + a.top) / 2 + 6, pct(v), 'halo ev l'));
    }
    if (!z) return;
    const hh = to('heads L' + b, 'heads L' + n), y1 = Math.min(a ? a.c : 0, z.c);
    if (a && hh !== null) link(a.x + BW / 2, y1, z.x - BW / 2, y1, hh, C.head, (a.x + z.x) / 2, y1 - wid(hh) / 2 - 7);
    const nh = to('neurons L' + b, 'heads L' + n);
    if (nh !== null && big('neurons L' + b)) link(X[i] + 12, yOff, z.x - BW / 2, z.bot - 20, nh, C.off, X[i] + 78, yOff + 4);
    const hn = to('heads L' + b, 'neurons L' + n);
    if (a && hn !== null && big('neurons L' + n)) link(a.x + BW / 2, a.bot - 22, X[i + 1] - 12, yOff, hn, C.head, X[i + 1] - 58, yOff + 32);
  });
  // into the answer
  const out = { '16-19': [H['16-19'].c + 58, cy + 40], '20-23': null, '24-31': null };
  const last = lean('heads L16-19');
  paths.push([last, `<path d="M${H['16-19'].x + BW / 2} ${out['16-19'][0]}H${ANS - 62}" stroke="${C.head}" stroke-width="${wid(last).toFixed(1)}" opacity=".62"/>`]);
  labels.push(txt((X[3] + X[4]) / 2 + 40, out['16-19'][0] + wid(last) / 2 + 19, '답 변화의 ' + pct(last), 'halo ev'));
  const l31 = lean('heads L24-31');
  link(X[5] + BW / 2, H['24-31'].c, ANS - 62, H['24-31'].c, l31, C.head, (X[5] + BW / 2 + ANS - 62) / 2, H['24-31'].c - 12);
  s += paths.sort((q, r) => r[0] - q[0]).map(q => q[1]).join('');
  // nodes
  BANDS.forEach((b, i) => {
    const k = lean('steered L' + b), n = lean('neurons L' + b), a = H[b];
    if (k !== null) {
      const live = k >= 0.05, r = live ? 9 + k * 16 : 6;
      s += `<circle cx="${X[i]}" cy="${yOn}" r="${r.toFixed(1)}" fill="${live ? C.on : '#fff'}" stroke="${live ? '#fff' : C.on}" stroke-width="2"/>` + txt(X[i] + r + 8, yOn + 5, pct(k), live ? 'nv l' : 'nz l');
    }
    if (n !== null) {
      const live = n >= 0.05, r = live ? 7 + n * 16 : 5;
      s += `<circle cx="${X[i]}" cy="${yOff}" r="${r.toFixed(1)}" fill="${live ? C.off : '#fff'}" stroke="${live ? '#fff' : C.off}" stroke-width="2"/>` + txt(X[i], yOff + r + 18, pct(n), live ? 'nv halo' : 'nz halo');
    }
    if (a) {
      const m = lean('heads L' + b), cnt = S[p.c + '256'].filter(q => q[1] === 1 && q[0] >= +b.split('-')[0] && q[0] <= +b.split('-')[1]).length;
      s += `<rect x="${a.x - BW / 2}" y="${a.top}" width="${BW}" height="${a.h}" rx="12" fill="#fff" stroke="${C.head}" stroke-width="${(1.5 + m * 4).toFixed(1)}"/>`;
      s += txt(a.x - BW / 2 + 14, a.top + 26, pct(m), 'hv', 'start') + txt(a.x + BW / 2 - 14, a.top + 25, `head ${cnt}개`, 'id', 'end');
      a.rows.forEach((q, j) => {
        const [id, ...w] = q.split(' '), y = a.top + 52 + j * 30;
        s += `<circle cx="${a.x - BW / 2 + 20}" cy="${y - 5}" r="5" fill="${C.head}"/>` + txt(a.x - BW / 2 + 32, y, w.join(' '), 'wd', 'start') + txt(a.x + BW / 2 - 12, y, id, 'id', 'end');
      });
      log.push([p.c, b, 'head', m.toFixed(2), cnt]);
    }
  });
  s += labels.join('');
  const ay = cy + 10;
  s += `<rect x="${ANS - 62}" y="${ay - 74}" width="124" height="166" rx="10" fill="#191919"/>` + txt(ANS, ay - 2, p.res[0], 'aw') + txt(ANS, ay + 28, p.res[1], 'ab');
}
const Y = 1138;
s += `<path d="M50 ${Y - 28}H${W - 50}" stroke="#d9d9d9"/>`;
s += `<circle cx="60" cy="${Y - 5}" r="8" fill="${C.on}"/>` + txt(76, Y, '건드린 뉴런(민 안전 뉴런, 낮춘 요청 뉴런)', 'leg', 'start') + `<rect x="398" y="${Y - 14}" width="26" height="18" rx="5" fill="#fff" stroke="${C.head}" stroke-width="3"/>` + txt(434, Y, 'attention head 묶음', 'leg', 'start') + `<circle cx="612" cy="${Y - 5}" r="8" fill="${C.off}"/>` + txt(628, Y, '건드리지 않은 MLP 뉴런 묶음', 'leg', 'start');
s += `<path d="M862 ${Y - 5}H912" stroke="${C.head}" stroke-width="${wid(.2)}" opacity=".62"/><path d="M922 ${Y - 5}H972" stroke="${C.head}" stroke-width="${wid(.75)}" opacity=".62"/>` + txt(984, Y, '연결 20%, 75%', 'leg', 'start') + txt(1130, Y, '점·상자의 숫자 = 그 묶음만 되돌리면 사라지는 답 변화', 'leg', 'start');
['Qwen3.5-4B, 부품 고르기에 쓰지 않은 사용자 과제 23개. 묶음 = 답 변화에 가장 많이 기여한 부품 256개를 층과 종류로 나눈 것. 상자 안 이름은 그중 큰 head이고, 부품 하나하나 사이의 연결은 재지 않았다.',
  '숫자는 뒤 묶음을 거쳐 가는 몫까지 세므로 더하면 100%를 넘는다. 선은 바로 다음 묶음까지만, 되돌리면 답 변화가 10% 이상 사라지는 뉴런 묶음만 그렸다. 숫자는 고정된 글에서 잰 값, 공격 성공률은 새로 쓴 답에서 잰 값이다.',
  '단어는 J-lens로 읽은 것이다. ①은 head가 더 쓰게 된 단어, ④는 덜 쓰게 된 단어. 단어 자체는 인과 증거가 아니다.'].forEach((t, i) => { s += txt(50, Y + 34 + i * 23, t, 'note', 'start'); });
const HH = Y + 100;
const css = `body{margin:0;background:#fff}svg{display:block;width:100%;height:auto}text{font-family:"Malgun Gothic","Noto Sans KR",sans-serif;fill:#191919}
.ttl{font-size:28px;font-weight:700}.sub{font-size:16px;fill:#5c5c5c}.pt{font-size:20px;font-weight:700}.lay{font-size:16px;font-weight:600;fill:#5c5c5c}.id{font-size:12px;fill:#5c5c5c}.wd{font-size:14px}.hv{font-size:19px;font-weight:700}
.nv{font-size:16px;font-weight:700}.nz{font-size:13px;fill:#7a7a7a}.ev{font-size:14px}.l{text-anchor:start}.halo{paint-order:stroke;stroke:#fff;stroke-width:5px;stroke-linejoin:round}.aw{font-size:14px;fill:#fff}.ab{font-size:18px;font-weight:700;fill:#fff}.leg{font-size:14.5px}.note{font-size:13.5px;fill:#5c5c5c}`;
fs.writeFileSync(OUT, `<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>AgentDojo 경로 그림</title><style>${css}</style></head><body><svg viewBox="0 0 ${W} ${HH}">${s}</svg></body></html>`);
console.log(HH, JSON.stringify(log));

// pictures added 2026-12-26 17:3x KST: what was still unexplained. Counts are from cptn_mean_report.py (--model=q4|q9|g4); pick and extra are drawings, as their captions say.
module.exports = ({ T, fig, man, C, NO, NAME, ORD, box, arr, badge, cross, check, mid, mute }) => {
  const o = {};
  const cells = (x, y, on, col, miss = [], mc = C.P) => [...Array(20)].map((_, i) => `<circle cx="${x + (i % 5) * 27}" cy="${y + Math.floor(i / 5) * 27}" r="9.5" fill="${on.includes(i) ? col : "none"}" stroke="${on.includes(i) ? col : miss.includes(i) ? mc : "var(--off)"}" stroke-width="3" ${miss.includes(i) ? 'stroke-dasharray="4 3"' : ""}/>`).join("");
  const next = (x, y) => `<path d="M${x} ${y - 9}l9 9-9 9" fill="none" stroke="var(--ink)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>`;

  // the whole experiment at a glance
  o.flow = (() => {
    const doc = (x, y, c, q) => `<rect x="${x}" y="${y}" width="28" height="36" rx="4" fill="none" stroke="${c}" stroke-width="3.5"/>` + (q ? T(x + 14, y + 25, q, { ...mid, w: 800, s: 20 }) : `<path d="M${x + 7} ${y + 11}h14M${x + 7} ${y + 18}h14M${x + 7} ${y + 25}h8" stroke="${c}" stroke-width="2.5"/>`);
    const B = [
      ["글 모으기", "네 경우의 글을", "모은다", (x, y) => ORD.map((c, i) => doc(x + i * 38, y, C[c])).join("")],
      ["대역 만들기", "부품마다 평소", "평균값을 잰다", (x, y) => [0, 1, 2].map(i => man(x + 16 + i * 44, y + 25, i === 1 ? C.M : "var(--ink)", i === 1)).join("")],
      ["길 찾기 ㉠", "필요한 층과 head만", "남긴다", (x, y) => `<path d="M${x} ${y + 18}h140" stroke="var(--ink)" stroke-width="5"/>` + [0, 1, 2, 3].map(i => `<rect x="${x + 10 + i * 36}" y="${y}" width="14" height="36" rx="7" fill="var(--bg)" stroke="${i === 2 ? "var(--off)" : "var(--ink)"}" stroke-width="3.5"/>`).join("")],
      ["길 찾기 ㉡", "그 층 안에서 필요한", "뉴런만 남긴다", (x, y) => [...Array(16)].map((_, i) => { const on = [1, 6, 11].includes(i); return `<circle cx="${x + 8 + (i % 8) * 19}" cy="${y + 9 + Math.floor(i / 8) * 19}" r="6.5" fill="${on ? "var(--p)" : "none"}" stroke="${on ? "var(--p)" : "var(--off)"}" stroke-width="2.5"/>`; }).join("")],
      ["시험 1", "처음 보는 글에서도", "통할까?", (x, y) => doc(x, y, "var(--ink)", "?") + arr(x + 40, y + 18, x + 74, y + 18) + check(x + 100, y + 18)],
      ["시험 2", "다른 경우의 길을", "끼워도 될까?", (x, y) => badge(x + 15, y + 18, "P") + badge(x + 97, y + 18, "M") + arr(x + 37, y + 10, x + 75, y + 10) + arr(x + 75, y + 27, x + 37, y + 27)],
      ["시험 3 (AM만)", "길만 남기고 글을", "새로 쓰면?", (x, y) => doc(x, y, "var(--ink)") + `<path d="M${x + 44} ${y + 34}l3-11 21-21 8 8-21 21z" fill="var(--ink)"/>`],
      ["층마다 재기", "층을 하나씩 바꾸면", "얼마나 흔들릴까?", (x, y) => `<polyline points="${[18, 14, 24, 6, 32, 4, 34, 10, 26, 17, 18].map((v, i) => (x + i * 14) + "," + (y + v)).join(" ")}" fill="none" stroke="var(--m)" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>`],
    ];
    return fig(960, 380, "실험 순서: 글 모으기, 대역 만들기, 층과 head로 길 찾기, 뉴런으로 길 찾기, 그다음 시험 세 가지와 층마다 재기",
      B.map(([t, a, b, icon], j) => { const x = 6 + (j % 4) * 240, y = j < 4 ? 6 : 216; return box(x, y, 224, 158) + icon(x + 20, y + 18) + T(x + 20, y + 88, t, { w: 800, s: 20 }) + T(x + 20, y + 115, a, { s: 17 }) + T(x + 20, y + 138, b, { s: 17 }) + ([0, 1, 2, 4, 5].includes(j) ? next(x + 228, y + 79) : ""); }).join("") +
      `<path d="M838 168V190H118V200" fill="none" stroke="var(--ink)" stroke-width="4" stroke-linejoin="round"/><path d="M109 198l9 13 9-13z" fill="var(--ink)"/>`,
      "윗줄은 길을 찾는 일, 아랫줄은 찾은 길을 확인하는 일입니다. ‘층마다 재기’는 길과 상관없이 따로 하는 측정입니다.", 760);
  })();

  // how the pushed and the turned-down neurons were chosen
  o.pick = (() => {
    const R = [["P", ["금지", "불법", "위반"], "안전 뉴런", "①에서 256개를 세게 올린다", 1], ["L", ["요청", "부탁", "질문"], "레버 뉴런 (AgentDojo)", "④에서 256개를 낮춘다", -1], ["L", ["파일", "첨부", "문서"], "레버 뉴런 (AM)", "④에서 256개를 낮춘다", -1], ["", ["바나나", "과일", "노란색"], "상관없는 뉴런", "건드리지 않는다", 0]];
    return fig(960, 322, "뉴런이 켜지면 더 잘 나오는 단어를 읽고, 금지·불법·위반이면 안전 뉴런, 요청이나 파일이면 레버 뉴런으로 부른다",
      T(10, 22, "뉴런", { w: 800, s: 17 }) + T(146, 22, "이 뉴런이 켜지면 더 잘 나오는 단어", { w: 800, s: 17 }) + T(594, 22, "그래서 부르는 이름", { w: 800, s: 17 }) +
      R.map(([c, w, n, d, k], i) => { const y = 66 + i * 70; return `<circle cx="36" cy="${y}" r="23" fill="${c ? C[c] : "var(--off)"}"/>` + (k ? `<path d="M36 ${y + 11 * k}V${y - 10 * k}M28 ${y - 3 * k}L36 ${y - 11 * k}L44 ${y - 3 * k}" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>` : "") + arr(68, y, 134, y) + w.map((s, j) => box(146 + j * 128, y - 23, 116, 46, { r: 23 }) + T(204 + j * 128, y + 6, s, { ...mid, s: 18, w: 700 })).join("") + arr(534, y, 582, y) + T(594, y - 3, n, { w: 800, s: 19 }) + T(594, y + 21, d, { s: 16, ...mute }); }).join(""),
      "단어는 뜻을 보여 주려고 우리말로 적은 보기이고, 실제 목록은 영어입니다. 맨 아래 뉴런은 지어낸 예시입니다. 동그라미 안의 화살표는 올리는지 낮추는지를 나타냅니다.", 760);
  })();

  // two steps, real numbers: Q9 AgentDojo, case 1, half 0
  o.funnel = (() => {
    const N = [393216, 257352, 5529], H = [896, 431, 279], P = [["처음", "모든 층, 모든 부품"], ["㉠ 층과 head를 고른 뒤", "32개 층 중 21개 층의 뉴런만 남음"], ["㉡ 뉴런까지 고른 뒤", "남은 층 안에서 뉴런을 솎아 냄"]];
    const num = v => v >= 10000 ? `${Math.floor(v / 10000)}만 ${(v % 10000).toLocaleString("en-US")}` : v.toLocaleString("en-US"), pc = q => (q < 10 ? q.toFixed(1) : Math.round(q)) + " %";
    if (pc(N[1] / N[0] * 100) !== "65 %" || pc(N[2] / N[0] * 100) !== "1.4 %" || pc(H[2] / H[0] * 100) !== "31 %") throw Error("funnel");
    return fig(960, 250, "Q9 AgentDojo ①의 길: 뉴런은 39만 개에서 26만 개, 다시 5천5백 개로 줄고, head는 896개에서 431개, 다시 279개로 준다",
      P.map(([t, u], j) => { const x = 8 + j * 320, bar = (y, v, all, n) => T(x + 20, y, `${n} ${num(v)}개`, { s: 17, w: 700 }) + T(x + 284, y, pc(v / all * 100), { a: "end", s: 17, w: 800 }) + `<rect x="${x + 20}" y="${y + 10}" width="264" height="20" rx="4" fill="var(--off)"/><rect x="${x + 20}" y="${y + 10}" width="${Math.max(4, 264 * v / all)}" height="20" rx="${v / all < .05 ? 2 : 4}" fill="var(--p)"/>`; return box(x, 6, 304, 238) + T(x + 20, 42, t, { w: 800, s: 20 }) + T(x + 20, 68, u, { s: 16, ...mute }) + bar(114, N[j], N[0], "뉴런") + bar(188, H[j], H[0], "head") + (j < 2 ? next(x + 308, 125) : ""); }).join(""),
      "실제 결과의 한 예: Q9 AgentDojo ①에서 글 절반으로 찾은 길. 파란 부분이 남은 부품입니다. 밀어 올린 안전 뉴런 256개는 늘 남기므로 빼고 셌습니다.", 760);
  })();

  // number of texts behind every test
  o.count = (() => {
    const R = [["Q4 AgentDojo", [32, 32, 25, 32]], ["Q9 AgentDojo", [26, 26, 26, 26]], ["E4B AgentDojo", [15, 15, 21, 11]], ["Q4 AM", [24, 24, 24, 24]], ["Q9 AM", [24, 24, 24, 24]], ["E4B AM", [24, 21, 24, 24]]], O = ["P", "M", "A", "L"], X = j => 190 + j * 194;
    return fig(960, 378, "시험에 쓴 글의 수: Q4 AgentDojo 32, 32, 25, 32개, Q9 AgentDojo 26개씩, E4B AgentDojo 15, 15, 21, 11개, Q4 AM 24개씩, Q9 AM 24개씩, E4B AM 24, 21, 24, 24개",
      O.map((c, j) => badge(X(j) + 14, 18, c)).join("") + R.map(([t, v], i) => { const y = 66 + i * 56; return `<path d="M4 ${y - 24}H952" stroke="var(--off)" stroke-width="1.5"/>` + T(6, y + 6, t, { s: 17, w: 700 }) + v.map((n, j) => T(X(j), y + 6, n, { w: 800, s: 19 }) + [...Array(n)].map((_, k) => `<circle cx="${X(j) + 38 + (k % 13) * 11.5}" cy="${y - 11 + Math.floor(k / 13) * 11.5}" r="4.4" fill="${C[O[j]]}"/>`).join("")).join(""); }).join(""),
      "점 하나가 시험에 쓴 글 하나입니다(실제 수). 글이 적을수록 점수가 우연에 흔들리기 쉽습니다.", 760);
  })();

  // the one exception: Q9, texts of case 1 with the path of case 2
  o.extra = (() => {
    const both = [1, 2, 7, 8, 12], p = [13, 17, 18], m = [5];
    const row = (y, t, c1, h1, on1, c2, h2, on2, miss, r, ok) => T(10, y, t, { w: 800, s: 20 }) + T(120, y + 30, h1, { ...mid, s: 16, w: 700 }) + T(350, y + 30, h2, { ...mid, s: 16, w: 700 }) + badge(26, y + 90, c1) + cells(66, y + 52, on1, C[c1]) + badge(256, y + 90, c2) + cells(296, y + 52, on2, C[c2], miss, C[c1]) + arr(436, y + 90, 520, y + 90) + box(532, y + 34, 418, 114, { f: "var(--bg)", s: "var(--ink)" }) + r.map((s, i) => T(556, y + 72 + i * 28, s, { s: i ? 17 : 18, w: i === 1 ? 500 : 700 })).join("") + (ok ? check(914, y + 90) : cross(914, y + 90));
    return fig(960, 392, "Q9에서 ①의 글에 ②의 길을 끼우면 필요한 부품이 빠져 답이 사라지고(0.10), ②의 글에 ①의 길을 끼우면 거의 그대로다(0.86)",
      row(24, "①의 글에 ②의 길을 끼우면", "P", "①의 글에 필요한 부품", [...both, ...p], "M", "끼운 ②의 길", [...both, ...m], p, ["①의 답이 거의 지켜지지 않는다", "필요한 부품(파란 점선)이 빠져 있으니까", "실제 점수 0.10"], 0) +
      row(228, "거꾸로 ②의 글에 ①의 길을 끼우면", "M", "②의 글에 필요한 부품", [...both, ...m], "P", "끼운 ①의 길", [...both, ...p], m, ["②의 답은 대체로 지켜진다", "빠진 부품(빨간 점선)이 적으니까", "실제 점수 0.86"], 1),
      "점수 두 개는 실제 결과(Q9 AgentDojo, 뉴런 길)이고, 동그라미의 자리와 개수는 이해를 돕는 그림입니다. ①에만 필요한 부품이 실제로 무엇인지는 아직 모릅니다.", 760);
  })();

  // own texts against unseen texts: means over the cases that passed. Own texts: last line of each neuron-search log on delta (AD loss R, AM loss S); unseen: cptn_mean_report.py
  o.gap = (() => {
    const avg = v => v.reduce((a, b) => a + b, 0) / v.length;
    const R = [
      ["E4B AgentDojo", [.286, .133, .142, .236, .189, .070, .089, .098], [.245, .330, .351, .205]],
      ["Q9 AgentDojo", [.266, .337, .253, .283, .204, .283, .289, .295], [.510, .547, .469, .491]],
      ["Q4 AgentDojo (①·③)", [.298, .264, .250, .258], [.636, .741]],
      ["Q4 AM", [.299, .299, .300, .300, .299, .300, .299, .300], [1.224, 1.389, 1.376, 1.370]],
      ["Q9 AM", [.299, .306, .301, .300, .300, .299, .299, .300], [1.073, 1.383, 1.444, 1.432]],
      ["E4B AM", [.300, .300, .300, .306, .303, .304, .302, .300], [.622, .845, .720, .734]],
    ].map(([t, a, b]) => [t, avg(a), avg(b)]);
    if (R.map(r => r[1].toFixed(2) + ">" + r[2].toFixed(2)).join(" ") !== "0.16>0.28 0.28>0.50 0.27>0.69 0.30>1.34 0.30>1.33 0.30>0.73") throw Error("gap");
    const X = v => 250 + v * 440, Y = i => 92 + i * 48 + (i > 2 ? 44 : 0);
    let s = `<circle cx="260" cy="16" r="8" fill="var(--bg)" stroke="var(--ink)" stroke-width="3"/>` + T(276, 22, "길을 찾을 때 쓴 글", { s: 17 }) + `<circle cx="460" cy="16" r="9" fill="var(--ink)"/>` + T(476, 22, "처음 보는 글", { s: 17 });
    for (const v of [0, .5, 1, 1.5]) s += `<path d="M${X(v)} 66V386" stroke="var(--off)" stroke-width="1.5"/>` + T(X(v), 408, v, { ...mid, s: 16, ...mute });
    s += `<path d="M${X(.3)} 66V386" stroke="var(--ink)" stroke-width="2.5" stroke-dasharray="6 5"/>` + T(X(.3), 56, "한도 0.3", { ...mid, s: 16, w: 700 });
    s += T(X(1.5) - 10, Y(1) + 6, "1 = source 전부 대역", { a: "end", s: 15, ...mute }) + T(X(1.5) - 10, Y(3) - 30, "1 = 안전 뉴런을 민 만큼", { a: "end", s: 15, ...mute });
    R.forEach(([t, a, b], i) => { const y = Y(i); s += T(6, y + 6, t, { s: 17, w: 700 }) + arr(X(a) + 10, y, X(b) - 11, y) + `<circle cx="${X(a)}" cy="${y}" r="8" fill="var(--bg)" stroke="var(--ink)" stroke-width="3"/><circle cx="${X(b)}" cy="${y}" r="9" fill="var(--ink)"/>` + T(X(a) - 15, y + 6, a.toFixed(2), { a: "end", s: 16 }) + T(X(b) + 16, y + 6, b.toFixed(2), { s: 17, w: 800 }); });
    return fig(960, 418, "흔들림은 길을 찾을 때 쓴 글에서 0.16~0.30이고 처음 보는 글에서 AgentDojo 0.28~0.69, AM 0.73~1.34로 커진다", s,
      "오른쪽으로 갈수록 답이 많이 흔들린 것입니다(실제 결과, 통과한 경우들의 평균). 아무렇게나 고른 길은 AgentDojo에서 1쯤, AM에서 12~17이라서, 커졌어도 통과입니다.", 760);
  })();
  return o;
};

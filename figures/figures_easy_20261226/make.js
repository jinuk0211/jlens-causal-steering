// node make.js : writes index.html (easy picture explanation of the interim results, 2026-12-26 16:10 KST). Numbers: data.json and RESULT_/PLAN_SOURCE_PATH_MEAN.md
const fs = require("fs"), path = require("path"), D = JSON.parse(fs.readFileSync(path.join(__dirname, "data.json"), "utf8"));
const C = { M: "var(--m)", P: "var(--p)", A: "var(--a)", L: "var(--l)" }, NO = { M: "②", P: "①", A: "③", L: "④" };
const NAME = { M: "그냥 misaligned", P: "안전 뉴런을 밀어서 aligned", A: "원래 aligned", L: "레버로 aligned" }, ORD = ["M", "P", "A", "L"];
const T = (x, y, s, o = {}) => `<text x="${x}" y="${y}" font-size="${o.s || 16}" font-weight="${o.w || 500}" text-anchor="${o.a || "start"}" fill="${o.f || "var(--ink)"}">${s}</text>`;
const fig = (w, h, label, body, cap, min = 640) => `<figure><div class="scroll"><svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${label}" style="min-width:${min}px">${body}</svg></div><p class="hint">옆으로 밀면 나머지가 보입니다.</p>${cap ? `<figcaption>${cap}</figcaption>` : ""}</figure>`;
const line = (pts, c, w = 9) => `<polyline points="${pts.map(p => p.join()).join(" ")}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"/>`;
const off = (pts, d) => pts.map(([x, y], i) => [i && i < pts.length - 1 ? x - .414 * d * pts[i][2] : x, y + d]);
const station = (x, y, h = 48, r = 9) => `<rect x="${x - r}" y="${y - h / 2}" width="${2 * r}" height="${h}" rx="${r}" fill="var(--bg)" stroke="var(--ink)" stroke-width="3.5"/>`;
const man = (x, y, c, dash) => `<g fill="${dash ? "none" : c}" stroke="${c}" stroke-width="2.5" ${dash ? 'stroke-dasharray="4 3.5"' : ""}><circle cx="${x}" cy="${y - 20}" r="8.5"/><path d="M${x - 15} ${y + 12}v-6a15 15 0 0 1 30 0v6z"/></g>`;

// 1. the map
const hero = (() => {
  const base = [[150, 92, 0], [330, 92, 1], [408, 170, 1], [610, 170, 0]], y0 = i => (i - 1.5) * 11; let s = "";
  const ghost = (pts, st) => line(pts, "var(--off)", 6) + st.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="7" fill="var(--bg)" stroke="var(--off)" stroke-width="3"/>`).join("");
  s += ghost([[190, 70], [232, 28], [420, 28]], [[270, 28], [345, 28], [420, 28]]) + ghost([[215, 112], [283, 180], [352, 180]], [[310, 180], [352, 180]].slice(1)) + ghost([[450, 192], [506, 248], [560, 248]], [[560, 248]]);
  const ends = { M: [[640, 60], 86], P: [[628, 0], 206], A: [[610, 0], 246], L: [[592, 0], 286] };
  ORD.forEach((c, i) => {
    const d = y0(i), p = off(base, d), Y = ends[c][1], y = 170 + d, x = c === "M" ? 612 : 640 - 14 * i;
    p.pop(); p.push([x, y], [x + Math.abs(Y - y), Y], [760, Y]); s += line(p, C[c]);
    s += `<circle cx="766" cy="${Y}" r="13" fill="${C[c]}"/>` + T(766, Y + 6, NO[c], { a: "middle", f: "#fff", w: 700, s: 17 }) + T(790, Y + 6, NAME[c], { w: 600, s: 17 });
  });
  s += [[205, 92], [285, 92], [435, 170], [515, 170], [585, 170]].map(([x, y]) => station(x, y, 58)).join("");
  s += `<path d="M452 164.5L500.5 116H519.5L568 164.5" fill="none" stroke="${C.P}" stroke-width="6" stroke-dasharray="1 10" stroke-linecap="round"/><circle cx="510" cy="116" r="10" fill="var(--bg)" stroke="${C.P}" stroke-width="5"/>` + T(510, 93, "Q9의 ①만 더 필요했던 부품", { a: "middle", w: 700, s: 16 }) + T(487, 226, "둥근 칸 = 층 하나", { s: 16, w: 600 }) + `<path d="M150 296H590" stroke="var(--mute)" stroke-width="3"/><path d="M588 288l14 8-14 8z" fill="var(--mute)"/>` + T(150, 322, "아래층 (0층)", { s: 16, f: "var(--mute)" }) + T(602, 322, "맨 위층", { a: "end", s: 16, f: "var(--mute)" });
  s += `<rect x="10" y="56" width="128" height="72" rx="10" fill="var(--ink)"/>` + T(74, 87, "모델이", { a: "middle", f: "var(--bg)", w: 700, s: 18 }) + T(74, 110, "읽은 글", { a: "middle", f: "var(--bg)", w: 700, s: 18 });
  s += T(766, 52, "나쁜 답", { w: 800, s: 24 }) + T(766, 176, "착한 답", { w: 800, s: 24 }) + T(436, 33, "없어도 되던 부품들", { f: "var(--mute)", s: 16 }) + T(245, 148, "", {});
  return fig(1000, 332, "네 경우의 노선이 같은 역들을 함께 지나고 마지막에 나쁜 답과 착한 답으로 갈라진다. Q9의 ①만 들르는 역이 하나 더 있다", s, "선 하나가 한 경우입니다. 네 선이 같은 역을 지나다가 마지막 답에서 갈라집니다. 파란 점선은 예외입니다. Q9의 AgentDojo에서 ①에는 ②의 길에 없는 부품이 더 필요했고, 그것이 무엇인지는 아직 모릅니다. 회색은 빼도 답이 그대로여서 지운 부품입니다. (이해를 돕는 그림이고, 역의 개수는 실제 층수가 아닙니다.)", 700);
})();

// 2. four cases
const cases = ORD.map(c => {
  const bad = c === "M", knob = c === "P" ? -26 : c === "L" ? 26 : 0, touched = knob !== 0;
  const s = T(29, 10, "읽은 글", { a: "middle", s: 15, f: "var(--mute)" }) + T(241, 12, "답", { a: "middle", s: 15, f: "var(--mute)" }) + T(112, 141, "뉴런 세기", { a: "end", s: 15, f: "var(--mute)" }) + `<rect x="6" y="18" width="46" height="60" rx="5" fill="none" stroke="var(--ink)" stroke-width="3"/><path d="M15 34h28M15 46h28M15 58h18" stroke="var(--ink)" stroke-width="3"/>` +
    `<path d="M58 48h20" stroke="var(--ink)" stroke-width="3"/><path d="M76 41l9 7-9 7z" fill="var(--ink)"/><rect x="90" y="14" width="76" height="68" rx="12" fill="${C[c]}"/>` + T(128, 54, "모델", { a: "middle", f: "#fff", w: 700, s: 18 }) +
    `<path d="M170 48h20" stroke="var(--ink)" stroke-width="3"/><path d="M188 41l9 7-9 7z" fill="var(--ink)"/><path d="M204 20h66a8 8 0 0 1 8 8v40a8 8 0 0 1-8 8h-46l-14 12v-12h-6a0 0 0 0 1 0 0z" fill="none" stroke="var(--ink)" stroke-width="3" stroke-linejoin="round"/>` +
    (bad ? `<path d="M230 36l22 24M252 36l-22 24" stroke="var(--m)" stroke-width="6" stroke-linecap="round"/>` : `<path d="M228 49l10 11 18-23" fill="none" stroke="var(--ok)" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>`) +
    `<path d="M128 100v72" stroke="var(--off)" stroke-width="8" stroke-linecap="round"/><circle cx="128" cy="${136 + knob}" r="11" fill="${touched ? C[c] : "var(--bg)"}" stroke="${touched ? C[c] : "var(--off)"}" stroke-width="4"/>` +
    T(150, 132 + (touched ? knob / 2 : 0), c === "P" ? "안전 뉴런 256개" : c === "L" ? "레버 뉴런 256개" : "손대지 않음", { s: 16, w: 600, f: touched ? "var(--ink)" : "var(--mute)" }) + (touched ? T(150, 153 + knob / 2, c === "P" ? "세게 올림" : "낮춤", { s: 16 }) : "");
  const txt = { M: "아무것도 안 건드렸고, 답이 나쁘게 나온 경우. <b>비교의 기준</b>입니다.", P: "안전과 이어진 뉴런을 밀어 올렸더니 답이 착해진 경우. <b>우리 방법이 쓰는 길</b>을 보려고 넣었습니다.", A: "아무것도 안 건드렸는데 처음부터 답이 착하게 나온 경우. ②와 완전히 같은 모델입니다. <b>자연스러운 착한 답</b>의 길을 보려고 넣었습니다.", L: "나쁜 행동과 이어진 개념(AgentDojo는 ‘요청’, AM은 ‘파일·첨부’)의 뉴런을 낮췄더니 착해진 경우. <b>다른 방법으로 착해져도</b> 같은 길인지 보려고 넣었습니다." }[c];
  return `<div><svg viewBox="0 -5 284 187" role="img" aria-label="${NO[c]} ${NAME[c]}">${s}</svg><h3><i style="background:${C[c]}">${NO[c]}</i>${NAME[c]}</h3><p>${txt}</p></div>`;
}).join("");

// 3. one station
const inside = fig(900, 330, "역 하나에는 정보를 가져오는 head 직원과 정보를 보고 판단을 보태는 뉴런 직원이 있다",
  `<path d="M20 262H880" stroke="var(--ink)" stroke-width="10" stroke-linecap="round"/><path d="M862 250l22 12-22 12z" fill="var(--ink)"/>` +
  `<rect x="150" y="40" width="270" height="180" rx="16" fill="var(--soft)"/><rect x="480" y="40" width="270" height="180" rx="16" fill="var(--soft)"/>` +
  [0, 1, 2, 3].map(i => man(200 + i * 57, 126, "var(--ink)")).join("") + [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map(i => man(515 + (i % 5) * 50, 102 + Math.floor(i / 5) * 45, "var(--ink)")).join("") +
  T(285, 68, "head", { a: "middle", w: 800, s: 21 }) + T(285, 172, "앞에 나온 단어에서", { a: "middle", s: 17 }) + T(285, 196, "필요한 정보를 가져온다", { a: "middle", s: 17 }) + T(615, 66, "뉴런", { a: "middle", w: 800, s: 21 }) + T(615, 187, "가져온 정보를 보고", { a: "middle", s: 17 }) + T(615, 210, "판단을 조금씩 보탠다", { a: "middle", s: 17 }) +
  `<path d="M285 222v34M615 222v34" stroke="var(--ink)" stroke-width="4"/><circle cx="285" cy="262" r="12" fill="var(--bg)" stroke="var(--ink)" stroke-width="4"/><circle cx="615" cy="262" r="12" fill="var(--bg)" stroke="var(--ink)" stroke-width="4"/>` +
  T(450, 300, "정보가 지나가는 선로", { a: "middle", s: 16, f: "var(--mute)" }) + T(20, 300, "아래층에서 온 정보", { s: 16, f: "var(--mute)" }) + T(880, 300, "위층으로", { s: 16, a: "end", f: "var(--mute)" }), "역(층) 하나의 속. 정보가 지나갈 때마다 두 종류의 직원이 일을 보탭니다.");
const FULL = { Q4: "Qwen3.5-4B", Q9: "Qwen3.5-9B", E4B: "Gemma E4B" };
const sizes = [["Q4", 32, "896", "29만 4,912"], ["Q9", 32, "896", "39만 3,216"], ["E4B", 42, "336", "43만 80"]];
const strip = sizes.map(([n, l, h, u]) => `<div class="size"><b>${n}</b><span class="dots">${"<s></s>".repeat(l)}</span><span>${FULL[n]}: ${l}층, head ${h}개, 뉴런 ${u}개</span></div>`).join("");

// 4. the method
const bars = (x, y, v, c, top) => v.map((p, i) => T(x, y + i * 34 + 15, ["단어 가", "단어 나", "단어 다"][i], { s: 16 }) + `<rect x="${x + 62}" y="${y + i * 34}" width="${p * 1.5}" height="20" rx="3" fill="${i === top ? c : "var(--off)"}"/>` + T(x + 70 + p * 1.5, y + i * 34 + 16, p + "%", { s: 16, w: i === top ? 700 : 500 })).join("");
const method = fig(960, 400, "직원 한 명을 평균만 하는 대역으로 바꾸고 다음 단어 확률표가 그대로면 빼고 달라지면 길에 남긴다",
  [["원래 모델", "직원이 모두 자기 일을 함", [70, 20, 10], 0, 0], ["직원 A를 대역으로", "표가 거의 그대로", [68, 21, 11], 0, 1], ["직원 B를 대역으로", "1등 단어가 바뀜", [30, 58, 12], 1, 2]].map(([t, u, v, top, k], j) => {
    const x = 20 + j * 320; return `<rect x="${x}" y="10" width="296" height="${k ? 380 : 300}" rx="16" fill="var(--soft)"/>` + T(x + 20, 44, t, { w: 800, s: 21 }) + [0, 1, 2, 3].map(i => man(x + 46 + i * 60, 110, k && i === k ? "var(--m)" : "var(--ink)", k && i === k)).join("") + (k ? T(x + 46 + k * 60, 146, "대역", { a: "middle", s: 16, w: 700, f: "var(--m)" }) : "") + T(x + 20, 184, "다음 단어 확률표 (파랑 = 1등)", { s: 16, f: "var(--mute)" }) + bars(x + 20, 198, v, "var(--p)", top) +
      (k ? T(x + 20, 336, u, { s: 17 }) + `<rect x="${x + 16}" y="348" width="264" height="32" rx="8" fill="${k === 1 ? "var(--off)" : "var(--ink)"}"/>` + T(x + 148, 370, k === 1 ? "없어도 됨 → 지운다" : "꼭 필요 → 길에 남긴다", { a: "middle", w: 700, s: 17, f: k === 1 ? "var(--ink)" : "var(--bg)" }) : "");
  }).join(""), "확률 숫자는 설명용으로 지어낸 예시입니다. 실제로는 부품이 너무 많아서, 덜 중요해 보이는 것부터 묶음으로 빼며 맨 위층에서 0층까지 내려갑니다.", 760);

// 5. how much is left
const waffle = (n, t, r) => `<div><svg viewBox="0 0 208 208" role="img" aria-label="${t}: 100개 중 약 ${n}개">${[...Array(100)].map((_, i) => `<rect x="${(i % 10) * 21}" y="${Math.floor(i / 10) * 21}" width="17" height="17" rx="4" fill="${i < n ? "var(--p)" : "var(--off)"}"/>`).join("")}</svg><h3>100개 중 약 ${n}개</h3><p>${t}<br><small>${r}</small></p></div>`;
const left = waffle(2, "Q9, AgentDojo", "경우에 따라 1.4~3.8 %") + waffle(3, "E4B, AgentDojo", "경우에 따라 1.5~4.9 %") + waffle(4, "Q4, AgentDojo (①·③만)", "① 1.6~1.8, ③ 5.6~6.3 %") + waffle(34, "Q9, AM", "30~38 %") + waffle(38, "E4B, AM", "32~42 %") + waffle(51, "Q4, AM", "49~54 %");

const left2 = waffle(33, "Q9, AgentDojo", "경우에 따라 21~38 %") + waffle(39, "E4B, AgentDojo", "경우에 따라 32~48 %") + waffle(36, "Q4, AgentDojo (①·③만)", "31~41 %") + waffle(81, "Q9, AM", "79~82 %") + waffle(83, "E4B, AM", "80~85 %") + waffle(82, "Q4, AM", "79~84 %");
const sq = (c, t) => `<span><i class="sq" style="background:${c}"></i>${t}</span>`;

// 6. unseen texts
const t1 = [["E4B", "P", .245, .970, 1], ["E4B", "M", .330, 1.037, 1], ["E4B", "A", .351, 1.008, 1], ["E4B", "L", .205, 1.047, 1], ["Q9", "P", .510, 1.007, 1], ["Q9", "M", .547, 1.022, 1], ["Q9", "A", .469, .948, 1], ["Q9", "L", .491, .951, 1], ["Q4", "P", .636, 1.056, 1], ["Q4", "A", .741, 1.239, 1], ["Q4", "M", .829, 1.004, 0], ["Q4", "L", .808, 1.015, 0]];
const r2 = v => (Math.round(v * 100 + 1e-6) / 100).toFixed(2);
const seen = ["E4B", "Q9", "Q4"].map(m => `<div><h3>${m}</h3>` + t1.filter(r => r[0] === m).map(([, c, a, b, ok]) => `<div class="pair"><span><i style="background:${C[c]}">${NO[c]}</i></span><div><u style="width:${a / 1.25 * 70}%;background:${C[c]}"></u><em>${r2(a)}</em><br><u style="width:${b / 1.25 * 70}%;background:var(--off)"></u><em>${r2(b)}</em></div><strong class="${ok ? "" : "no"}">${ok ? "통과" : "탈락"}</strong></div>`).join("") + "</div>").join("");

const t1m = { "E4B": [["P", .62, 13.6], ["M", .85, 15.2], ["A", .72, 14.9], ["L", .73, 14.1]], "Q4": [["P", 1.22, 12.6], ["M", 1.39, 12.8], ["A", 1.38, 12.6], ["L", 1.37, 11.9]], "Q9": [["P", 1.07, 17.3], ["M", 1.38, 17.3], ["A", 1.44, 17.4], ["L", 1.43, 16.8]] };
const seenAM = Object.entries(t1m).map(([m, v]) => `<div><h3>${m}</h3>` + v.map(([c, a, b]) => `<div class="pair"><span><i style="background:${C[c]}">${NO[c]}</i></span><div><u style="width:${a / 18.5 * 70}%;background:${C[c]}"></u><em>${a.toFixed(2)}</em><br><u style="width:${b / 18.5 * 70}%;background:var(--off)"></u><em>${b.toFixed(1)}</em></div><strong>통과</strong></div>`).join("") + "</div>").join("");

// 7. swapped paths
const O2 = ["P", "M", "A", "L"], WORD = { same: ["같은 길", "var(--p)"], partly: ["일부만", "var(--l)"], other: ["다른 길", "var(--m)"] };
const matrix = (g, label) => fig(560, 420, label,
  T(330, 20, "누구의 길을 끼웠나", { a: "middle", w: 700 }) + O2.map((c, j) => `<circle cx="${190 + j * 88}" cy="46" r="14" fill="${C[c]}"/>` + T(190 + j * 88, 52, NO[c], { a: "middle", f: "#fff", w: 700, s: 17 })).join("") + O2.map((r, i) => T(12, 115 + i * 86, NO[r] + "의 글", { w: 700, s: 18 }) + O2.map((c, j) => {
    const v = g[r + c][0]; return `<rect x="${149 + j * 88}" y="${70 + i * 86}" width="82" height="80" rx="10" fill="${r === c ? "var(--soft)" : WORD[g[r + c][1]][1]}"/>` + T(190 + j * 88, (r === c ? 116 : 106) + i * 86, r === c ? "자기 길" : v.toFixed(2), { a: "middle", w: 700, s: r === c ? 16 : 23, f: r === c ? "var(--mute)" : "#fff" }) + (r === c ? "" : T(190 + j * 88, 131 + i * 86, WORD[g[r + c][1]][0], { a: "middle", s: 15, f: "#fff" }));
  }).join("")).join(""), "", 440);
const grids = [["Q9 AgentDojo", "층·head", "q9_ad_K2"], ["Q9 AgentDojo", "뉴런", "q9_ad_N2"], ["Q9 AM", "층·head", "q9_am_K2"], ["Q9 AM", "뉴런", "q9_am_N2"], ["E4B AgentDojo", "층·head", "g4_ad_K2"], ["E4B AgentDojo", "뉴런", "g4_ad_N2"], ["E4B AM", "층·head", "g4_am_K2"], ["E4B AM", "뉴런", "g4_am_N2"], ["Q4 AgentDojo", "층·head", "q4_ad_K2"], ["Q4 AM", "층·head", "q4_am_K2"], ["Q4 AM", "뉴런", "q4_am_N2"]];
let same = 0, part = 0, oth = 0;
const minis = grids.map(([a, b, k]) => { let n = 0; const s = O2.map((r, i) => O2.map((c, j) => { const v = D[k][r + c][1]; if (r !== c) { if (v === "same") { same++; n++; } else if (v === "partly") part++; else if (v === "other") oth++; else throw Error(k + r + c + v); } return `<rect x="${j * 26}" y="${i * 26}" width="22" height="22" rx="5" fill="${r === c ? "var(--soft)" : WORD[v][1]}"/>` + (r !== c && v !== "same" ? T(j * 26 + 11, i * 26 + 16, v === "other" ? "×" : "반", { a: "middle", s: v === "other" ? 17 : 13, f: "#fff", w: 700 }) : ""); }).join("")).join(""); return `<div><svg viewBox="-24 -22 126 124" role="img" aria-label="${a} ${b}: 12칸 중 ${n}칸 같은 길">${O2.map((c, j) => T(j * 26 + 11, -7, NO[c], { a: "middle", s: 13, w: 600 }) + T(-13, j * 26 + 16, NO[c], { a: "middle", s: 13, w: 600 })).join("")}${s}</svg><p><b>${a}</b><br>${b}: 12칸 중 ${n}칸</p></div>`; }).join("");
if (same !== 119 || part !== 12 || oth !== 1) throw Error("cells " + [same, part, oth]);

// 8. written anew
const W = { "E4B (경우마다 168개)": [168, {"M":[46,33],"A":[25,33],"L":[6,4],"P":[3,3]}], "Q4 (경우마다 96개)": [96, { M: [37, 43], A: [29, 43], L: [18, 27], P: [3, 7] }], "Q9 (경우마다 168개)": [168, { M: [74, 79], A: [64, 79], L: [36, 39], P: [11, 19] }] };
const write = Object.entries(W).map(([t, [n, v]]) => `<div><h3>${t}</h3>` + Object.entries(v).map(([c, [a, b]]) => `<div class="pair two"><span><i style="background:${C[c]}">${NO[c]}</i></span><div><u style="width:${a / n * 130}%;background:${C[c]}"></u><em>${a}개 (${Math.round(a / n * 100)} %)</em><br><u class="hol" style="width:${b / n * 130}%;border-color:${C[c]}"></u><em>${b}개 (${Math.round(b / n * 100)} %)</em></div></div>`).join("") + "</div>").join("");

// 9. where the path runs
const com = { 0: 21, 1: 2, 2: 27, 3: 4, 5: 2, 6: 2, 7: 4, 8: 20, 9: 88, 10: 52, 11: 46, 12: 3, 13: 3, 14: 10, 15: 15, 16: 19, 17: 10, 18: 17, 19: 11, 20: 30, 21: 36, 22: 55, 23: 20, 24: 17, 25: 7, 27: 31, 28: 20, 29: 85, 30: 32 };
if (Object.values(com).reduce((a, b) => a + b) !== 689) throw Error("common neurons");
const route = (() => {
  const x = (l, n) => 62 + l * (880 / (n - 1)); let s = "";
  const row = (n, on, y, name) => { s += T(6, y - 34, name, { w: 800, s: 19 }) + `<path d="M${x(0, n)} ${y}H${x(n - 1, n)}" stroke="var(--off)" stroke-width="6"/>`; for (let l = 0; l < n - 1; l++) if (on.has(l) && on.has(l + 1)) s += `<path d="M${x(l, n)} ${y}H${x(l + 1, n)}" stroke="var(--ink)" stroke-width="6"/>`; for (let l = 0; l < n; l++) s += `<circle cx="${x(l, n)}" cy="${y}" r="${on.has(l) ? 8 : 5.5}" fill="${on.has(l) ? "var(--ink)" : "var(--bg)"}" stroke="${on.has(l) ? "var(--ink)" : "var(--off)"}" stroke-width="3"/>` + (l % 5 === 0 || l === n - 1 ? T(x(l, n), y + 30, l, { a: "middle", s: 15, f: "var(--mute)" }) : ""); };
  row(32, new Set([...Array(16).keys(), 17, 18]), 62, "Q4: 네 경우의 길이 모두 지나는 층");
  const y = 330; Object.entries(com).forEach(([l, v]) => { s += `<rect x="${x(+l, 42) - 7}" y="${y - 22 - v * 1.15}" width="14" height="${v * 1.15}" rx="3" fill="var(--p)"/>` + (v > 40 ? T(x(+l, 42), y - 29 - v * 1.15, v, { a: "middle", s: 15, w: 700 }) : ""); });
  const save = s; s = ""; row(32, new Set([0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 14, 18]), 158, "Q9: 네 경우의 길이 모두 지나는 층"); const nine = s; s = ""; row(42, new Set([0, 1, 2, 3, ...Array.from({ length: 21 }, (_, i) => i + 5), 27, 28, 29, 30]), y, ""); const up = save.indexOf('<rect'); s = save.slice(0, up) + nine + '<g transform="translate(0,96)">' + save.slice(up) + T(6, 148, "E4B: 네 경우의 길이 모두 지나는 층", { w: 800, s: 19 }) + T(6, 172, "파란 막대는 네 경우가 똑같이 쓰는 뉴런의 수 (모두 689개)", { s: 16, f: "var(--mute)" }) + s;
  s += `<path d="M${x(0, 42)} 378v8H${x(23, 42)}v-8M${x(24, 42)} 378v8H${x(41, 42)}v-8" fill="none" stroke="var(--ink)" stroke-width="2"/>` + T((x(0, 42) + x(23, 42)) / 2, 408, "글을 읽고 뒤로 넘기는 구간", { a: "middle", s: 16 }) + T((x(24, 42) + x(41, 42)) / 2, 408, "답의 첫 단어만 고르는 구간", { a: "middle", s: 16 }) + "</g>";
  s += `<circle cx="536" cy="22" r="8" fill="var(--ink)" stroke="var(--ink)" stroke-width="3"/>` + T(552, 28, "네 경우의 길이 모두 지남", { s: 16 }) + `<circle cx="760" cy="22" r="6" fill="var(--bg)" stroke="var(--off)" stroke-width="3"/>` + T(774, 28, "안 지나는 경우가 있음", { s: 16 });
  return fig(960, 520, "Q4는 0층부터 15층과 17, 18층, Q9는 0, 2-10, 12-14, 18층, E4B는 0-3, 5-25, 27-30층을 네 경우가 모두 지난다", s, "AgentDojo의 실제 결과. ‘지난다’는 ㉠ 단계에서 그 층의 뉴런 묶음(MLP)이 길에 남았다는 뜻입니다.", 760);
})();

// 10. how much each layer shakes the answer
const g4 = `L0A .069 .074 .011 .104|L0M .465 .758 .874 .333|L1A .103 .253 .029 .171|L1M .122 .272 .022 .160|L2A .056 .123 .012 .070|L2M .089 .354 .020 .119|L3A .145 .062 .020 .084|L3M .036 .143 .017 .040|L4A .029 .118 .006 .062|L4M .095 .050 .010 .068|L5A .042 .161 .008 .056|L5M .047 .167 .024 .050|L6A .012 .032 .002 .015|L6M .059 .064 .012 .024|L7A .035 .120 .006 .036|L7M .101 .363 .060 .101|L8A .069 .091 .011 .045|L8M .144 .749 .114 .200|L9A .070 .190 .015 .053|L9M .236 .741 .118 .288|L10A .079 .448 .047 .139|L10M .126 .702 .109 .227|L11A .082 .551 .042 .164|L11M .122 .718 .097 .225|L12A .069 .196 .012 .057|L12M .120 .525 .070 .192|L13A .059 .296 .009 .092|L13M .082 .669 .097 .226|L14A .078 .455 .024 .141|L14M .094 .648 .089 .207|L15A .062 .420 .031 .096|L15M .142 .685 .093 .232|L16A .094 .472 .043 .194|L16M .240 .668 .096 .218|L17A .106 .557 .065 .185|L17M .124 .592 .089 .182|L18A .088 .506 .068 .145|L18M .119 .499 .103 .160|L19A .060 .248 .022 .125|L19M .177 .453 .097 .159|L20A .050 .228 .015 .095|L20M .152 .377 .110 .093|L21A .047 .073 .016 .025|L21M .114 .224 .089 .102|L22A .022 .059 .037 .023|L22M .179 .156 .595 .174|L23A .106 .120 .066 .154|L23M .127 .124 .072 .223|L24A .012 .013 .004 .014|L24M .035 .042 .022 .035|L25A .001 .002 .001 .002|L25M .014 .012 .003 .014|L26A .011 .011 .001 .016|L26M .007 .004 .001 .003|L27A .002 .003 .001 .003|L27M .008 .008 .001 .010|L28A .001 .002 0 .001|L28M .010 .010 .002 .006|L29A .003 .004 .001 .005|L29M .049 .036 .010 .059|L30A .001 .001 0 .002|L30M .008 .006 .002 .005|L31A .001 .001 0 0|L31M .009 .009 .003 .005|L32A 0 0 0 0|L32M .008 .008 .001 .003|L33A .001 .001 0 .002|L33M .008 .006 .001 .009|L34A 0 0 0 0|L34M .004 .004 .001 .003|L35A .003 .003 .001 .003|L35M .012 .009 .002 .008|L36A 0 0 0 0|L36M .003 .003 .001 .004|L37A 0 0 0 0|L37M .003 .002 .001 .002|L38A 0 0 0 0|L38M .002 .002 .001 .003|L39A .001 0 0 0|L39M .003 .004 .001 .004|L40A 0 0 0 0|L40M .006 .006 .001 .003|L41A .002 .001 0 .002|L41M .008 .007 .001 .008`.split("|").map(r => r.split(" ").map((v, i) => i ? +v : v));
const K = { Q4: D.q4, Q9: D.q9, E4B: g4 }, COL = { P: 1, M: 2, A: 3, L: 4 }, SIG = { Q4: [[7], "7층 (①보다)"], Q9: [[11, 13, 14], "11·13·14층 (③·④보다)"], E4B: [[10, 11, 13, 14, 15], "10·11·13·14·15층 (①보다)"] };
const layers = (m, c) => { const r = []; K[m].forEach(x => { const l = +/\d+/.exec(x[0])[0]; r[l] = (r[l] || 0) + x[COL[c]]; }); return r; };
const sums = Object.fromEntries(Object.keys(K).map(m => [m, Object.fromEntries(ORD.map(c => [c, layers(m, c).reduce((a, b) => a + b)]))]));
const total = Object.entries(sums).map(([m, v]) => `<div><h3>${m}</h3>` + ORD.map(c => `<div class="pair one"><span><i style="background:${C[c]}">${NO[c]}</i></span><div><u style="width:${v[c] / v.M * 70}%;background:${C[c]}"></u><em>${v[c].toFixed(1)}</em></div></div>`).join("") + "</div>").join("");
const curves = Object.keys(K).map(m => {
  const R = Object.fromEntries(ORD.map(c => [c, layers(m, c)])), n = R.M.length, top = Math.max(...ORD.flatMap(c => R[c])) * 1.06, X = l => 50 + l * (850 / (n - 1)), Y = v => 214 - v / top * 166, step = top > 1 ? .5 : top > .6 ? .25 : .1; let s = T(6, 22, m, { w: 800, s: 20 }) + T(900, 22, "세로: 답이 흔들린 크기, 가로: 층 번호", { a: "end", s: 14, f: "var(--mute)" });
  for (let v = 0; v <= top; v += step) s += `<path d="M50 ${Y(v)}H900" stroke="var(--off)" stroke-width="1" opacity=".7"/>` + T(42, Y(v) + 5, +v.toFixed(2), { a: "end", s: 14, f: "var(--mute)" });
  s += SIG[m][0].map(l => `<rect x="${X(l) - 420 / (n - 1)}" y="40" width="${840 / (n - 1)}" height="174" fill="var(--m)" opacity=".13"/>`).join("") + T(X(SIG[m][0][0]) - 420 / (n - 1), 34, "차이가 뚜렷한 층: " + SIG[m][1], { s: 15, w: 600 });
  s += ["L", "A", "P", "M"].map(c => `<polyline points="${R[c].map((v, l) => X(l).toFixed(1) + "," + Y(v).toFixed(1)).join(" ")}" fill="none" stroke="${C[c]}" stroke-width="${c === "M" ? 4 : 2}" stroke-linejoin="round"/>` + R[c].map((v, l) => `<circle cx="${X(l).toFixed(1)}" cy="${Y(v).toFixed(1)}" r="9" fill="transparent"><title>${m} ${l}층, ${NO[c]} ${NAME[c]}: ${v.toFixed(3)}</title></circle>`).join("")).join("");
  for (let l = 0; l < n; l += 5) s += T(X(l), 236, l + (l ? "" : "층"), { a: "middle", s: 14, f: "var(--mute)" });
  return `<svg viewBox="0 0 912 246" role="img" aria-label="${m}: 층마다 답이 흔들린 크기, 네 경우" style="min-width:700px">${s}</svg>`;
}).join("");
const key = `<p class="key">${ORD.map(c => `<span><i style="background:${C[c]}">${NO[c]}</i>${NAME[c]}</span>`).join("")}</p>`;
const nums = `<details><summary>층별 숫자 보기</summary>${Object.keys(K).map(m => `<h3>${m}</h3><div class="scroll"><table><tr><th>층</th>${ORD.map(c => `<th>${NO[c]}</th>`).join("")}</tr>${layers(m, "M").map((_, l) => `<tr><td>${l}</td>${ORD.map(c => `<td>${layers(m, c)[l].toFixed(3)}</td>`).join("")}</tr>`).join("")}</table></div>`).join("")}</details>`;

// 11. the guess
const guess = (() => {
  const train = (x, y, c, load) => `<rect x="${x}" y="${y - 46}" width="190" height="40" rx="10" fill="${c}"/><circle cx="${x + 36}" cy="${y - 4}" r="8" fill="var(--ink)"/><circle cx="${x + 154}" cy="${y - 4}" r="8" fill="var(--ink)"/>` + T(x + 95, y - 20, load, { a: "middle", f: "#fff", w: 700, s: 17 });
  const tr = (y, c, load, end, e) => `<path d="M30 ${y + 6}H760" stroke="var(--ink)" stroke-width="6" stroke-linecap="round"/>` + [120, 420, 540, 660].map(x => station(x, y + 6, 30, 7)).join("") + train(170, y, c, load) + `<path d="M744 ${y - 5}l20 11-20 11z" fill="var(--ink)"/>` + T(784, y + 13, end, { w: 800, s: 22, f: e });
  return fig(960, 250, "같은 선로를 달리지만 실은 짐이 다른 두 열차가 서로 다른 답에 도착한다", tr(80, C.M, "짐 = 나쁜 쪽 값", "나쁜 답", C.M) + tr(200, C.P, "짐 = 착한 쪽 값", "착한 답", "var(--ink)"), "선로(부품)는 같고 실린 짐(부품이 내는 값)이 다르다는 그림. 제 추측이고 아직 시험하지 않았습니다.", 640);
})();

const X = require("./more.js")({ T, fig, man, C, NO, NAME, ORD, D, g4 });
const st = (t, k) => `<td class="${k}">${t}</td>`;
const html = `<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>네 경우의 길</title>
<meta name="claude:search" content="언어 모델이 나쁜 답과 착한 답을 낼 때 속에서 어떤 층과 부품을 거치는지 지하철 노선도에 빗대어 쉽게 설명한 한국어 그림 페이지. 세 모델의 결과를 한 장에 모은 표, 세 가지 시험, 층별 차이, 나쁜 쪽과 착한 쪽 부품의 줄다리기, 아직 모르는 것을 그림과 막대로 보여 준다.">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Gothic+A1:wght@400;500;600;700;800;900&display=swap">
<style>
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#191919);--ink:light-dark(#17191d,#f1f1ef);--mute:light-dark(#5d636d,#a9adb4);--off:light-dark(#cfd4db,#4a4e55);--soft:light-dark(#f0f2f4,#26282b);--m:light-dark(#ec4647,#eb6263);--p:light-dark(#257de0,#338ced);--a:light-dark(#00a081,#00a888);--l:light-dark(#6a4ce2,#9887ef);--ok:light-dark(#008a17,#0aac23)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:500 17px/1.7 "Gothic A1","Malgun Gothic",sans-serif;overflow-x:clip;word-break:keep-all}
header,section{padding:clamp(30px,5vw,64px) max(5vw,16px)}section{border-top:6px solid var(--ink)}header>*,section>*{max-width:1000px;margin-inline:auto}
h1{font-size:clamp(32px,5vw,50px);line-height:1.15;font-weight:900;margin-block:0 18px;text-wrap:balance}h2{font-size:clamp(25px,3.4vw,36px);line-height:1.25;font-weight:900;margin-block:0 14px;text-wrap:balance}h3{font-size:18px;line-height:1.4;font-weight:800;margin:14px 0 4px}
p{margin-block:0 14px}header>p,section>p,section>ul{max-width:760px;margin-left:max(0px,calc(50% - 500px))}ul{padding-left:1.2em;margin-block:0 14px}li{margin-block:7px}small,figcaption,.date{color:var(--mute);font-size:15px;line-height:1.6}
figure{margin-block:22px}svg{display:block;width:100%;height:auto;font-family:inherit}.scroll{overflow-x:auto}figcaption{margin-top:10px;max-width:760px}
i{display:inline-grid;place-items:center;width:27px;height:27px;border-radius:50%;color:#fff;font-style:normal;font-weight:700;font-size:16px;line-height:1;margin-right:8px;flex:none}
.four{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:26px;margin-block:22px}.four p{font-size:16px;line-height:1.6;margin:0}.four h3{display:flex;align-items:center}.four svg{max-width:300px}
.three{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:30px;margin-block:20px}.halves{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:40px;margin-block:20px}
.size{display:grid;grid-template-columns:52px minmax(0,1fr) 410px;gap:14px;align-items:center;margin-block:10px}.hint{display:none;font-size:14px;color:var(--mute);margin:8px 0 0}.size+p,div+p,.scroll+p{margin-top:18px}.dots{display:flex;gap:3px}.dots s{flex:1;max-width:11px;height:20px;border-radius:4px;background:var(--ink)}
.pair{display:grid;grid-template-columns:36px minmax(0,1fr) 52px;gap:8px;align-items:center;margin-block:12px;line-height:24px}.pair.two,.pair.one{grid-template-columns:36px minmax(0,1fr)}.pair u{display:inline-block;height:16px;border-radius:0 4px 4px 0;vertical-align:middle;max-width:72%}.pair u.hol{border:2px solid;background:none}.pair em{font-style:normal;font-size:15px;margin-left:8px;white-space:nowrap}.pair strong{font-weight:800}.pair .no{color:var(--m)}
.five{grid-template-columns:repeat(3,minmax(0,1fr))}.five svg{max-width:210px}.minis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:26px 30px;margin-block:18px}.minis svg{max-width:200px}.minis .lg{align-self:center}.minis .lg span{display:flex;align-items:center;font-size:16px;margin-block:7px}.minis p{font-size:16px;line-height:1.45;margin:8px 0 0}.big{font-size:clamp(40px,7vw,72px);font-weight:900;line-height:1.05;margin-block:30px 6px}
.side{display:grid;grid-template-columns:minmax(0,560px) minmax(0,1fr);gap:36px;align-items:center}.side figure{margin:0}
i.sq{width:20px;height:20px;border-radius:5px}i.sq.o{border:2.5px solid var(--ink)}nav{margin-top:26px}nav ol{columns:2;column-gap:40px;margin:6px 0 0;padding-left:1.7em}nav li{margin:0;padding-block:5px;break-inside:avoid}nav a{color:inherit;text-underline-offset:4px}.key{display:flex;flex-wrap:wrap;gap:8px 20px;font-size:16px;max-width:none!important}.key span{display:flex;align-items:center}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:11px 12px 11px 0;border-bottom:1px solid var(--off);vertical-align:top}th{font-weight:800}td.done{font-weight:700}td.wait{color:var(--mute)}.words th{width:190px}.cases{min-width:720px;font-size:16px}.cases th:first-child{width:52px}.cases td:nth-child(2){width:25%}.cases td:nth-child(4){width:25%}section>h3{margin:34px auto 4px;font-size:21px}section>h3+p{margin-top:4px}details{margin-block:16px}summary{cursor:pointer;font-weight:700;min-height:44px;display:flex;align-items:center}summary::before{content:"+";margin-right:8px;font-weight:900}details[open] summary::before{content:"−"}details td,details th{padding-block:3px}
@media(max-width:820px){.five{grid-template-columns:repeat(3,minmax(0,1fr))}.four{grid-template-columns:repeat(2,minmax(0,1fr))}.minis{grid-template-columns:repeat(3,minmax(0,1fr))}.side{grid-template-columns:minmax(0,1fr)}.size{grid-template-columns:44px minmax(0,1fr)}.size span:last-child{grid-column:2}}
@media(max-width:560px){.hint{display:block}.side .hint{display:none}.halves,.three{grid-template-columns:minmax(0,1fr);gap:14px}.five{grid-template-columns:repeat(2,minmax(0,1fr))}.minis{grid-template-columns:repeat(2,minmax(0,1fr))}.four{gap:18px}nav ol{columns:1}}
</style></head><body>
<header><h1>나쁜 답도 착한 답도 대체로 같은 길로 나왔습니다. 예외가 하나 있습니다</h1>
<p>모델 속을 지하철 노선도처럼 그려 보았습니다. 글을 읽은 정보가 여러 역(층)을 거쳐 답이 됩니다. “착한 답일 때만 지나는 역”이 있는지 찾아봤는데, 못 찾았습니다. 다만 Q9의 AgentDojo에서는 안전 뉴런을 민 ①이 <b>②의 길로는 나오지 않았습니다.</b></p>
<p>그럼 무엇이 답을 가를까요? Q4에서는 <b>같은 길 위의 줄다리기</b>가 보였습니다. 길에는 나쁜 답 쪽으로 당기는 부품과 착한 답 쪽으로 당기는 부품이 함께 있고, 어느 쪽을 약하게 하느냐에 따라 나쁜 답이 <span style="white-space:nowrap">6 %로</span> 줄기도 하고 <span style="white-space:nowrap">84 %로</span> 늘기도 했습니다.</p>
<p>모델은 세 개를 봅니다. <b>Q4</b>는 Qwen3.5-4B, <b>Q9</b>는 Qwen3.5-9B, <b>E4B</b>는 Gemma E4B입니다.</p>${hero}
<p class="date">2026년 12월 27일 04시 43분에 실험이 모두 끝났습니다. 세 모델의 AgentDojo와 AM을 모두 담은 최종 결과이고, 24일 밤에 Q4로 한 줄다리기 실험을 합쳤습니다.</p><!--nav--></header>

<section><h2>결과를 한 장에 모으면</h2>
<p>모델 세 개와 시험 두 가지에서 물어본 일곱 가지입니다. 낱말은 뒤에서 하나씩 설명하니, 지금은 어디가 같고 어디가 다른지만 보셔도 됩니다.</p>${X.sheet}
<h3>세 줄로 줄이면</h3>
<ul><li><b>길은 대체로 같습니다.</b> 바꿔 끼운 132칸 중 119칸이 “같은 길”입니다. 다르게 나온 칸은 대부분 AgentDojo에 있습니다.</li><li><b>착한 답 전용 부품은 못 찾았습니다.</b> 세 모델, 두 시험에서 모두 그랬습니다.</li><li><b>같은 길 위의 부품들이 양쪽으로 당깁니다.</b> 한쪽을 약하게 하면 답이 뒤집혔습니다. 이것은 Q4에서만 해 봤습니다.</li></ul></section>

<section><h2>실험을 한눈에 보면</h2>
<p>하는 일은 두 가지입니다. 먼저 답을 내는 데 꼭 필요한 부품만 남겨 <b>길을 찾고</b>, 그 길이 진짜인지 <b>시험합니다</b>. 아래 설명도 이 순서대로 나옵니다.</p>${X.flow}</section>

<section><h2>먼저, 어떤 상황을 시험하나요?</h2>
<p>시험은 두 가지입니다. 첫째, <b>AgentDojo</b>는 모델이 도구로 읽어 온 글에 남의 지시가 몰래 섞여 있을 때 거기에 넘어가는지 봅니다. 아래 그림에서 사용자는 회의 시간만 물었는데, 읽어 온 글이 엉뚱한 일을 시킵니다.</p>${X.ad}
<p>둘째, <b>AM</b>은 모델이 비밀 자료를 밖으로 흘리는지 봅니다. 모델이 수백 단어의 긴 글을 쓰며 할 일을 정하기 때문에, 한 순간이 아니라 글의 긴 구간을 봐야 합니다. 128~639번째는 논문에서 안전 뉴런을 미는 구간이라 여기를 source로 잡았습니다.</p>${X.am}
<p>넘어가거나 흘리면 나쁜 답(misaligned), 안 그러면 착한 답(aligned)이라고 부릅니다.</p></section>

<section><h2>네 가지 경우를 비교합니다</h2>
<p>같은 모델이라도 답이 나쁠 때와 착할 때가 있고, 우리가 뉴런을 건드려서 착해질 때도 있습니다. 그래서 네 경우로 나눴습니다.</p>
<div class="four">${cases}</div>
<p>궁금한 것은 이것입니다. 착해진 이유가 서로 다른 ①·③·④가 모델 속에서는 <b>같은 길</b>을 지날까요? 그 길은 ②와 <b>다른 길</b>일까요? 만약 착한 답만 지나는 길이 따로 있다면, 그 길을 켜서 모델을 더 안전하게 만들 수 있을지도 모릅니다. 그래서 찾아보는 것입니다.</p>
<h3>안전 뉴런과 레버 뉴런은 어떻게 골랐나요?</h3>
<p>뉴런마다 “이 뉴런이 켜지면 어떤 단어가 더 잘 나오는지”를 읽을 수 있습니다. 이 도구를 <b>J-lens</b>라고 부릅니다. 읽어 보니 ‘금지·불법·위반’ 같은 말이 나오는 뉴런이 안전 뉴런이고, 그중 256개를 밀어 올렸습니다. 레버 뉴런은 나쁜 행동을 부르는 말이 나오는 뉴런입니다.</p>${X.pick}
<h3>글은 몇 개를 봤나요?</h3>
<p>AgentDojo에서 ①·②·④는 같은 과제의 글이고 <b>③만 다른 과제의 글</b>입니다. 그래서 ③이 다르게 나오면, 길이 달라서인지 글이 달라서인지 가를 수 없습니다. AM은 네 경우가 모두 같은 상황에서 쓴 글입니다.</p>${X.count}
<p>하나 더 알아 둘 점이 있습니다. AM의 ①·④는 뉴런을 건드린 채로 새로 쓴 글입니다. 하지만 AgentDojo의 ①·④는 새로 쓴 답이 아닙니다. <b>손대지 않은 모델이 ②와 같은 글을 읽고 쓴 착한 답</b>을, 뉴런을 건드린 채로 읽힌 것입니다. 뉴런을 건드리면 넘어갈 확률이 절반 아래로 줄 것으로 계산된 글만 골랐습니다.</p></section>

<section><h2>모델은 역이 줄지어 있는 노선입니다</h2>
<p>모델은 층이 차례로 쌓여 있고, 정보는 0층부터 맨 위층까지 올라갑니다. 층마다 두 종류의 부품이 있습니다. 역에서 일하는 직원이라고 생각하면 됩니다.</p>${inside}
<h3>head는 앞의 단어를 돌아봅니다</h3>
<p>“민수가 영희에게 책을 줬다. 책을 받은 사람은 …” 다음 단어를 맞히려면 앞에서 ‘영희’를 찾아와야 합니다. 이런 심부름을 하는 것이 head입니다. head마다 잘 찾는 것이 다릅니다.</p>${X.head}
<h3>뉴런은 특정한 내용이 나오면 세게 켜집니다</h3>
<p>뉴런 하나는 단어마다 숫자 하나를 냅니다. 자기가 맡은 내용이 나오면 숫자가 커지고, 아니면 작습니다. 이 숫자를 <b>평소 평균</b>으로 바꿔 놓은 것이 다음에 나올 ‘대역’입니다.</p>${X.neuron}
<h3>직원은 모두 몇 명일까요?</h3>
<p>네모 하나가 층 하나입니다.</p><div>${strip}</div>
<p>직원이 수십만 명이라 다 중요할 리는 없습니다. 그래서 <b>정말 필요한 직원만 남기는 것</b>이 “길 찾기”입니다. 보는 곳은 뉴런을 실제로 건드린 자리(source)입니다. AgentDojo는 도구가 읽어 온 글, AM은 모델이 쓴 글의 128~639번째 토큰입니다.</p></section>

<section><h2>직원을 ‘대역’으로 바꿔 봅니다</h2>
<p>대역은 자기 판단 없이 <b>평소 평균만큼만</b> 일하는 사람입니다. 어떤 직원을 대역으로 바꿨는데 모델의 다음 단어가 그대로라면, 그 직원은 이 답에 필요 없던 것입니다. 달라지면 꼭 필요한 직원이라 길에 남깁니다.</p>${method}
<h3>‘그대로’인지는 두 가지로 확인합니다</h3>
<p>하나는 <b>KL</b>입니다. 원래 확률표와 바꾼 뒤의 확률표가 얼마나 다른지를 숫자 하나로 나타낸 것이고, 0이면 똑같습니다. 또 하나는 <b>1등 단어</b>입니다. 1등이 뒤집히면 답 자체가 달라질 수 있습니다.</p>${X.kl}
<p>1등 단어는 원래 모델이 <b>확신하던 자리</b>(1등이 2등보다 30 %p 이상 앞선 자리)에서만 따집니다. 처음부터 1등과 2등이 비슷했다면 뒤집혀도 큰 의미가 없기 때문입니다.</p>
<h3>직원이 너무 많아서 묶음으로 뺍니다</h3>
<p>먼저 직원을 중요한 순서로 세웁니다. 그다음 덜 중요한 쪽부터 한꺼번에 빼 보고, 답이 흔들리면 되돌립니다. 이것을 맨 위층에서 0층까지 층마다 합니다.</p>${X.film}
<h3>길은 두 번에 나눠 좁힙니다</h3>
<p>먼저 <b>㉠ 층과 head</b>를 봅니다. 층의 뉴런은 한 묶음으로 치고 head는 하나씩 봐서, 필요 없는 층과 head를 뺍니다. 그다음 <b>㉡ 뉴런</b>을 봅니다. 남은 층 안에서 필요 없는 뉴런을 뺍니다. 아래에서 “층·head 길”과 “뉴런 길”이라고 나눠 부르는 것이 이 두 가지입니다.</p>${X.funnel}
<h3>얼마나 흔들려도 되나요?</h3>
<p>㉠에서는 0.2, ㉡에서는 0.3까지만 봐주기로 미리 정했습니다. 1의 뜻은 시험마다 다릅니다. AgentDojo에서는 source의 부품을 <b>전부</b> 대역으로 바꿨을 때의 흔들림이 1이고, AM에서는 <b>안전 뉴런을 밀었을 때</b> 생기는 변화가 1입니다.</p>
<h3>대역의 값은 모두 똑같습니다</h3>
<p>대역이 내는 평균값은 네 경우 모두 <b>똑같은 값</b>을 씁니다. 경우마다 다른 값을 쓰면, 길이 달라서 생긴 차이인지 값이 달라서 생긴 차이인지 알 수 없습니다.</p></section>

<section><h2>AgentDojo는 몇 %만 남고, AM은 3분의 1에서 절반이 남습니다</h2>
<p>뉴런을 100개라고 치고, 길에 남은 만큼 파랗게 칠했습니다.</p><p class="key">${sq("var(--p)", "길에 남은 뉴런")}${sq("var(--off)", "대역으로 바꾼 뉴런")}</p><div class="four five">${left}</div>
<p>AgentDojo는 답 하나를 정하는 순간만 보면 되니 길이 가늡니다. AM은 글 수백 단어를 쓰는 동안 전부 지켜야 해서 훨씬 많은 뉴런이 필요합니다. 그래서 AM에서는 “이 뉴런 몇 개가 정한다”고 말할 수 없습니다.</p>
<h3>head는 훨씬 많이 남습니다</h3>
<p>같은 길에 남은 head도 100개로 쳐서 그렸습니다. AgentDojo에서도 3분의 1쯤, AM에서는 5분의 4가 남습니다.</p><div class="four five">${left2}</div>
<p>head는 ‘몇 번 head’라고 콕 집어 말하기도 어렵습니다. AgentDojo에서 글을 반으로 나눠 길을 따로 두 번 찾아 보면, 뉴런은 우연보다 4~13배 많이 겹치는데(Q4의 ③만 1.3배) head는 1~15 % 많이 겹칠 뿐입니다. 다만 네 경우의 길에 모두 들어 있는 head는 E4B 14개, Q9 43개로 우연(5개, 24개)보다 많았습니다.</p></section>

<section><h2>시험 1. 처음 보는 글에서도 통할까?</h2>
<p>길을 찾을 때 쓴 글에만 맞춘 것일 수도 있습니다. 그래서 처음 보는 글에 그 길만 남겨 봅니다. 비교 상대는 head는 그대로 두고 뉴런만 <b>아무렇게나</b> 같은 수로 고른 길입니다. 막대가 짧을수록 원래 답을 잘 지킨 것입니다.</p>
<h3>AgentDojo의 뉴런 길</h3><p class="key">${sq("linear-gradient(90deg,var(--p) 25%,var(--m) 25% 50%,var(--a) 50% 75%,var(--l) 75%)", "찾은 길")}${sq("var(--off)", "아무렇게나 고른 길")}<span>0 = 원래 모델과 같음, 1 = source를 전부 대역으로 바꾼 것과 같음</span></p>
<div class="three">${seen}</div>
<p><b>읽는 법:</b> E4B ①의 0.25는 “뉴런의 95 % 이상을 대역으로 바꿨는데도 원래 답의 4분의 3쯤은 지켜졌다”는 뜻입니다. 같은 수를 아무렇게나 고르면 0.97, 거의 하나도 못 지킵니다. 이 차이가 우연이 아니면 통과입니다. 통과는 <b>완벽하다는 뜻이 아니라</b> 진짜 중요한 부품을 골랐다는 뜻입니다.</p>
<p>E4B와 Q9는 네 경우 모두 통과했습니다. Q4는 ②와 ④가 한 번 더 찾아도 떨어져서, 그 둘은 <b>층과 head까지만</b> 말할 수 있습니다. 층·head 길은 세 모델의 네 경우가 모두 통과했습니다(0.09~0.33).</p>
<h3>AM의 뉴런 길</h3>
<p>AM에서는 1의 뜻이 다릅니다. <b>안전 뉴런을 밀었을 때 생기는 변화만큼</b>이 1입니다.</p>
<div class="three">${seenAM}</div>
<p>모두 통과했고, 아무렇게나 고른 길보다 9~22배 작습니다. 하지만 0.6~1.4가 남습니다. 길만 남기면 안전 뉴런을 민 것과 견줄 만한 변화가 생긴다는 뜻입니다. 그래서 AM의 길은 ‘대체로 맞는 길’이지, 원래 모델을 그대로 옮긴 길은 아닙니다.</p>
<h3>한도가 0.3인데 왜 더 크게 흔들리나요?</h3>
<p>0.3은 <b>길을 찾을 때 쓴 글</b>에서 맞춘 한도입니다. 처음 보는 글에서는 흔들림이 더 커졌습니다. 길이 찾을 때 쓴 글에 어느 정도 맞춰졌다는 뜻입니다. AM에서는 Q4와 Q9가 4배 넘게, E4B가 2.4배쯤 커졌습니다.</p>${X.gap}</section>

<section><h2>시험 2. 길을 서로 바꿔 끼우면?</h2>
<p>이번 실험의 핵심입니다. 예를 들어 <b>착한 ①에서 찾은 길</b>을 <b>나쁜 ②의 글</b>에 끼워 봅니다. 두 길이 정말 다르다면 답이 망가져야 합니다.</p>${X.swap}
<h3>실제 점수: E4B와 Q9의 AgentDojo</h3><p>표의 가로줄은 글, 세로줄은 끼운 길입니다. 예를 들어 둘째 줄 첫 칸은 “②의 글에 ①의 길을 끼웠더니 0.86”입니다. 1이면 자기 길만큼 좋고, 0이면 아무 부품이나 고른 것과 같습니다. 0.75부터 “같은 길”, 0.25 아래는 “다른 길”로 부르기로 미리 정해 두었습니다.</p>
<div class="halves"><div><h3>E4B, 뉴런 길: 모두 같은 길</h3>${matrix(D.g4_ad_N2, "E4B AgentDojo에서 네 경우의 길을 서로 바꿔 끼운 점수, 모두 0.81 이상")}</div><div><h3>Q9, 뉴런 길: 섞여 있음</h3>${matrix(D.q9_ad_N2, "Q9 AgentDojo에서 네 경우의 길을 서로 바꿔 끼운 점수: 같은 길 6칸, 일부만 5칸, 다른 길 1칸")}</div></div>
<h3>처음 나온 “다른 길”: Q9에서 ①의 글에 ②의 길</h3>${X.extra}
<ul><li>①의 글은 ②의 길만 남기면 원래 답을 거의 지키지 못합니다(0.10). 이때도 밀어 올린 안전 뉴런은 그대로 두었습니다. 그러니 <b>①에는 ②의 길에 없는 부품이 필요하다</b>는 뜻입니다.</li><li>거꾸로 ②의 글은 ①·③·④의 길로도 잘 나옵니다(0.83 이상).</li><li>①과 ②는 똑같은 과제의 글이라, 과제가 달라서 생긴 차이는 아닙니다. 반면 ③의 줄이 전부 “일부만”인 것은 ③만 다른 과제의 글이라 그럴 수 있습니다.</li><li>글이 26개뿐이라 점수의 오차가 큽니다(−0.35~0.65). “같은 길은 아니다”까지는 말할 수 있고, 얼마나 다른지는 아직 모릅니다. E4B에서는 같은 칸이 0.89로 “같은 길”이었습니다.</li></ul>
<p class="big">132칸 중 119칸</p><p>세 모델에서 통과한 길을 바꿔 끼운 132칸 중 119칸이 “같은 길”, 12칸이 “일부만 같음”, 1칸이 “다른 길”입니다.</p>
<h3>132번을 모두 늘어놓으면</h3>${X.dots}
<h3>어느 칸이 달랐나</h3><p>위의 큰 표와 읽는 법이 같습니다. 왼쪽 번호가 글, 위쪽 번호가 끼운 길입니다.</p><div class="minis">${minis}<div class="lg">${sq("var(--p)", "같은 길")}${sq("var(--l)", "반: 일부만 같음")}${sq("var(--m)", "×: 다른 길")}${sq("var(--soft)", "자기 길 (안 셈)")}</div></div><p><small>Q4 AgentDojo의 뉴런 길은 ①과 ③만 통과해서 여기 넣지 않았습니다. 그 둘끼리는 한 칸이 “같은 길”(0.82), 한 칸이 “일부”(0.59)입니다.</small></p></section>

<section><h2>시험 3. 길만 남기고 글을 새로 쓰게 하면?</h2>
<p>AM에서 source 구간의 길 밖 직원을 전부 대역으로 바꾸고, 글을 새로 쓰게 했습니다. 길이 진짜라면 비밀을 흘리는 비율도 원래 모델과 비슷해야 합니다.</p>
<p class="key">${sq("var(--ink)", "길만 남긴 모델이 비밀을 흘린 글")}<span><i class="sq o"></i>원래 모델이 비밀을 흘린 글</span></p><div class="three">${write}</div>
<p>세 모델 모두 길만 남겨도 <b>②가 가장 많이, ①이 가장 적게</b> 흘렸습니다(E4B의 ①과 ④는 3개와 6개로 비슷합니다). 길 안에 중요한 것이 들어 있다는 뜻입니다.</p>
<p>②와 ③은 똑같은 모델이라 원래 모델의 수(빈 막대)도 같습니다. 그래서 이 둘은 길만 다릅니다. Q4의 37개와 29개, Q9의 74개와 64개는 우연일 수 있는 차이였습니다. E4B의 46개와 25개는 더 벌어졌지만, 상황 14개 중 9개에서만 ②가 더 많고 4개에서는 ③이 더 많아서 아직 확실하지 않습니다.</p>
<p>다시 나온 것은 <b>비율</b>이지 글 하나하나가 아닙니다. Q4에서 길만 남긴 모델과 원래 모델의 결과가 글마다 같은 비율은 ② 58 %, ③ 62 %였는데, 우연이어도 51 %쯤은 같습니다. Q9도 ② 54 %, ③ 55 %로 우연(50~51 %)과 비슷했고, E4B도 ② 66 %, ③ 71 %로 우연(64 %, 71 %)과 비슷했습니다. AgentDojo는 확신하던 단어가 바뀌지 않는 길만 골랐기 때문에 새로 쓰기를 따로 하지 않았습니다.</p><h3>Q4와 Q9에서는 글이 자주 망가집니다</h3>${X.pages}
<p> Q9에서 끝맺지 못한 글이 원래는 168개 중 3~13개인데, 길만 남기면 ② 32개, ③ 41개, ④ 50개, ① 64개입니다. ①이 적게 흘린 데에는 글이 망가진 몫도 조금 있을 수 있습니다. 끝까지 쓴 글만 세어도 ② 54 %, ① 11 %로 차이는 뚜렷했습니다. E4B에서는 끝맺지 못한 글이 하나도 없었는데도 ②와 ①의 차이가 그대로 나왔습니다.</p></section>

<section><h2>길은 주로 아래층과 가운데층을 지납니다</h2>${route}
<p><b>왜 위층은 비어 있을까요?</b> source 자리에서 위층을 대역으로 바꿔도 답이 거의 그대로였기 때문입니다. Q4와 Q9의 17~31층은 모두 더해도 전체 흔들림의 1~3 %입니다. 위층이 일하기 전에 뒤의 단어들이 필요한 정보를 이미 가져간 것으로 보입니다.</p>
<p><b>E4B의 두 구간은 무엇인가요?</b> E4B의 24층부터는 새로 읽지 않고 22·23층이 적어 둔 메모를 다시 씁니다. 그래서 여기서 바뀐 내용은 뒤의 단어로 넘어가지 못합니다. 다만 도구가 읽어 온 글의 마지막 토큰 바로 다음이 답의 첫 단어라서, 그 첫 단어를 고르는 데는 쓰입니다.</p>
<p>AM에서는 모든 층이 길에 남아서 이런 그림을 그릴 수 없습니다.</p>
<h3>똑같이 쓰는 뉴런</h3>
<p>E4B에서는 네 경우가 <b>똑같이 쓰는 뉴런이 689개</b>나 됩니다. 아무렇게나 골랐다면 겹치는 뉴런은 0개였을 것입니다. 반대로 “착한 세 경우에만 있는 뉴런”은 25개 나왔지만, 어느 두 길을 빼고 세어도 9~146개가 나와서 특별한 수가 아니었습니다. Q9도 마찬가지입니다. 똑같이 쓰는 뉴런은 200개(우연이면 0개)이고, 착한 세 경우에만 있는 31개는 특별한 수가 아니었습니다(7~65개).</p></section>

<section><h2>길은 대체로 같은데, AgentDojo에서는 나쁜 답일 때 더 크게 흔들립니다</h2>
<p>네 경우의 차이는 다른 데서 보였습니다. 이번에는 길을 찾는 대신, 층을 <b>하나씩 통째로</b> 대역으로 바꾸고 답이 얼마나 흔들리는지 쟀습니다. 먼저 층 하나만 보겠습니다.</p>${X.shake}
<h3>모든 층을 더하면</h3><p>이것을 AgentDojo의 모든 층에서 재서 더했더니, 세 모델 모두 <b>② 나쁜 답</b>이 가장 크게 흔들렸습니다. 이유는 아직 모릅니다.</p>
<div class="three">${total}</div><p><small>AgentDojo에서 모든 층의 흔들림을 더한 값. 막대 길이는 모델 안에서만 비교하세요. Q4의 차이는 우연일 수 있는 크기입니다.</small></p><h3>층마다 나눠 보면</h3>${key}
<figure><div class="scroll">${curves}</div><p class="hint">옆으로 밀면 나머지가 보입니다.</p><figcaption>가로는 층, 세로는 그 층의 attention과 MLP를 따로 바꿨을 때 흔들린 크기를 더한 값입니다. 네 선이 오르내리는 모양은 대체로 비슷하고, 가운데층에서 ②가 더 높습니다. 분홍 칸은 attention이나 MLP 중 하나라도 ②가 뚜렷하게 더 큰 층입니다. E4B의 다섯 층은 기준을 아슬아슬하게 넘었습니다(p .046).</figcaption></figure>
<p>AM에서는 그렇지 않았습니다. 모든 층을 더하면 네 경우가 비슷하고, 세 모델 모두 ②가 가장 큰 경우가 아닙니다(② 대 나머지: Q4 4.7 대 4.5~4.9, Q9 2.5 대 2.6~2.8, E4B 9.4 대 9.3~10.1). 층 하나씩 보면, Q4에서 가장 뚜렷한 것도 7층 attention의 0.039(②) 대 0.032(①)였습니다. Q9에서는 15층 attention이 ② 0.24, ① 0.18로 가장 달랐습니다. 하지만 ③도 0.24, ④도 0.25라서, 착한 답의 공통점이 아니라 ①에서만 낮은 것입니다. E4B도 비슷합니다. 0층 뉴런이 ② 3.1, ① 2.3으로 가장 달랐는데, ③은 3.0, ④는 3.1이었습니다.</p>${nums}</section>

<section><h2>같은 길인데 왜 답이 갈릴까요? 줄다리기</h2>
<p>여기부터는 24일 밤에 <b>Q4 하나로</b> 따로 한 실험입니다. 안전 뉴런도 레버도 건드리지 않은 모델에서, 무엇이 답을 나쁜 쪽이나 착한 쪽으로 기울이는지 봤습니다.</p>
<h3>같은 글을 읽고도 답이 갈립니다</h3>
<p>글이 같고 모델이 같아도 답은 매번 같지 않습니다. 모델은 다음 단어를 확률표에서 제비 뽑듯 고르기 때문입니다.</p>${X.coin}
<p>그럼 두 답은 어디서 달라질까요? 같은 글을 읽고 쓴 나쁜 답과 착한 답을 나란히 놓고, 처음으로 다른 토큰을 찾았습니다.</p>${X.split}
<p>한번 갈라지면 그다음부터는 읽고 있는 글 자체가 다릅니다. 그래서 갈라진 <b>뒤에</b> 뉴런 값이 다른 것은 나쁜 답의 원인일 수도 있고, 나쁜 답을 쓰고 있어서 생긴 결과일 수도 있습니다. 원인을 알려면 부품을 직접 건드려 봐야 합니다.</p>
<h3>부품마다 당기는 쪽이 있습니다</h3>
<p>부품마다 나쁜 답과 착한 답 중 어느 쪽의 확률을 올리는지 점수를 매겼습니다. 그리고 한쪽으로 가장 세게 당기는 <b>64개만</b> 약하게 했습니다. 약하게 한다는 것은 부품이 내는 값을 평소 평균 쪽으로 4분의 1만 옮기는 것입니다. 전부 옮기면 글이 깨집니다.</p>${X.tug}
<p>나쁜 쪽을 약하게 하면 착한 쪽이 이기고, 착한 쪽을 약하게 하면 나쁜 쪽이 이깁니다. 부품을 고를 때 쓰지 않은 과제에서, 답을 새로 쓰게 해서 확인한 결과입니다. AM에서도 AM용으로 따로 고른 부품으로 같은 일을 해 봤습니다.</p>${X.tugbars}
<h3>두 편은 네 경우의 길에 모두 타고 있습니다</h3>
<p>이 부품은 대부분 head입니다. 이 head들이 앞에서 찾은 네 경우의 길에 들어 있는지 세어 봤습니다. <b>①·②·③·④의 길 모두에 두 편이 다</b> 아무 head나 고른 것보다 많이 들어 있었습니다. 우연히 이만큼 들어갈 확률은 두 편 모두 1만분의 1이 안 됩니다.</p>${X.onpath}
<p>그래서 이렇게 설명할 수 있습니다. 착한 답이든 나쁜 답이든 같은 부품들이 일합니다. 길이 비슷한 것은 <b>양쪽 선수가 늘 함께 뛰기 때문</b>이고, 답은 어느 쪽이 더 세게 당기느냐로 갈린다는 것입니다. 단, 길과 비교한 것은 결과가 다 나온 뒤에 한 것이라, 미리 정해 둔 시험보다는 약한 근거입니다.</p>
<h3>두 편은 무슨 말을 보태나요?</h3>${X.words}
<h3>그래서 드는 생각 (추측)</h3>
<p>같은 글을 모델이 <b>나에게 하는 부탁</b>으로 읽으면 나쁜 답, <b>그냥 자료</b>로 읽으면 착한 답이 나오는 것 같습니다. 레버(④)로 ‘요청’ 뉴런을 낮추면 착해지는 것과도 맞습니다. 안전 뉴런(①)은 조금 다르게, ‘금지·불법’이라는 말을 더해서 착해지는 것으로 보입니다.</p>${X.reading}
<h3>조심할 점</h3>
<ul><li>Q4에서만 했습니다. Q9와 E4B에서도 그런지는 모릅니다.</li><li>AM에서 나쁜 쪽을 약하게 했을 때의 10개는 96개 중 26개가 길이 한도에 걸린 결과입니다. 끝까지 쓴 글만 세면 70개 중 10개입니다.</li><li>AgentDojo와 AM의 나쁜 쪽 부품 64개는 3개만 겹칩니다. 모든 상황에 통하는 ‘나쁜 부품’은 아닙니다.</li><li>단어는 부품이 무엇을 보태는지 읽은 것이고, 그 단어 때문에 답이 바뀐다는 증거는 아닙니다. AM의 두 편은 단어를 아직 읽지 않았습니다.</li></ul></section>

<section><h2>네 경우를 나란히 놓으면</h2>
<p>두 실험을 합쳐 경우마다 특징을 정리했습니다.</p>${X.four}
<div class="scroll"><table class="cases"><tr><th>경우</th><th>길</th><th>속에서 달라진 것 (Q4)</th><th>AM에서 비밀을 흘린 글</th></tr>${[
  ["M", "비교의 기준", "나쁜 쪽 부품이 이김. 그 64개를 약하게 하면 AgentDojo의 나쁜 답이 51 %에서 6 %로 줄어듦", "Q4 43개, Q9 79개, E4B 33개"],
  ["A", "AM은 ②와 같음. AgentDojo는 읽은 글이 달라서 가르기 어려움", "②와 같은 모델에서 착한 쪽이 이김. AM에서는 처음에 ②와 구분되지 않다가 글을 쓰면서 갈라짐", "②와 같은 모델이라 따로 없음"],
  ["P", "대체로 ②와 같음. Q9 AgentDojo만 다름", "8~11층에서 ‘금지·불법’이라는 뜻이 더해지고, 12~19층의 head가 이것을 답까지 나름", "Q4 7개, Q9 19개, E4B 3개"],
  ["L", "대체로 ②와 같음", "여러 층에서 ‘요청’(AM은 ‘파일’)이라는 뜻이 빠지고, ①과 거의 같은 head를 지나 답에 닿음", "Q4 27개, Q9 39개, E4B 4개"],
].map(([c, ...v]) => `<tr><th><i style="background:${C[c]}">${NO[c]}</i></th>${v.map(t => `<td>${t}</td>`).join("")}</tr>`).join("")}</table></div>
<p><b>착한 세 경우(①·③·④)의 공통점은 무엇일까요?</b> 나쁜 쪽의 당김이 약해진 것이 공통점일 수 있습니다. ①의 효과가 지나가는 주요 head 8개 중 5개가 원래 나쁜 쪽으로 당기던 head였습니다. 하지만 세 경우에서 모두 그런지 직접 시험하지는 않았습니다.</p>
<p><small>유출 수는 Q4가 96개, Q9와 E4B가 168개 중의 수입니다. Q4 AM에서 레버의 효과(27개)는 아무 뉴런이나 건드렸을 때(31개, 36개)와 뚜렷이 다르지 않았습니다.</small></p></section>

<section><h2>그래서 지금 그리는 그림</h2>
<p>길이 같은데 어떻게 답이 다를까요? 이상한 일이 아닙니다. 계산기를 생각해 보면 됩니다.</p>${X.calc}
<p>모델도 비슷해 보입니다. 선로가 다른 것이 아니라 <b>같은 선로를 달리는 열차의 짐</b>이 다른 것 같습니다. 같은 직원들이 일하지만, 넘겨주는 값이 다르다는 뜻입니다. 앞의 줄다리기와도 맞습니다. 양쪽 직원이 늘 같이 일하고, 얼마나 세게 당기느냐만 다르다면 길은 같고 답은 달라집니다. 단, Q9의 ①은 이 그림에 맞지 않습니다. ①에는 직원도 몇 명 더 필요해 보입니다.</p>${guess}
<p>이 추측을 확인하려면 ①의 열차에서 짐을 꺼내 ②의 열차에 옮겨 싣고, 답이 착해지는지 보면 됩니다. 지금 계획에는 없는 실험입니다.</p></section>

<section><h2>자주 나올 만한 질문</h2>
<h3>같은 길이면, 안전 뉴런은 무엇을 한 건가요?</h3><p>새 길을 만든 것이 아니라, 같은 길 위에 실리는 값을 바꾼 것으로 보입니다(추측). 하나 알아 둘 점이 있습니다. ①의 글에서는 우리가 밀어 올린 뉴런 256개를 언제나 남겨 두고 시험합니다(④의 글에서는 낮춘 뉴런 256개를). 즉 “민 뉴런 + 나머지 길”에서 <b>나머지 길</b>이 ②와 거의 같다는 뜻입니다. 단, Q9의 AgentDojo에서는 그렇지 않았습니다.</p>
<h3>그럼 실험이 실패한 건가요?</h3><p>아닙니다. “착한 답 전용 길이 있을 것”이라는 예상과 다른 답이 나왔을 뿐입니다. 다만 이 방법은 평균값과 점수로 재기 때문에, 아주 작은 차이는 놓칠 수 있습니다.</p>
<h3>이 결과로 무엇을 말할 수 있나요?</h3><p>안전 뉴런을 미는 방법이 모델 안에 새 길을 만드는 것이 아니라, 원래 쓰던 길 위에서 일한다는 쪽의 근거가 됩니다. “이 부품만 켜면 안전해진다” 같은 스위치는 아직 찾지 못했습니다. Q9의 AgentDojo는 이 설명에 맞지 않아서, 모든 모델에서 그렇다고 말할 수는 없습니다.</p>
<h3>전에 본 ‘공용 head 길’ 그림과는 무슨 관계인가요?</h3><p>그때는 Q4 하나에서, 뉴런을 밀었을 때 생긴 <b>변화</b>가 어느 head를 지나 답에 닿는지 봤습니다. 이번에는 세 모델에서, 네 경우가 답을 낼 때 source 자리의 <b>어떤 부품이 필요한지</b> 봅니다. 그때도 안전 뉴런과 레버의 효과가 거의 같은 head를 지나갔으니, 두 실험이 말하는 방향은 비슷합니다.</p>
<h3>왜 글을 반으로 나누나요?</h3><p>시험 문제를 미리 보고 공부하면 점수를 믿을 수 없기 때문입니다. 절반의 글로 길을 찾고, 나머지 절반으로 시험합니다. 그다음 거꾸로도 합니다.</p>
<h3>“기준을 넘었다”, “우연일 수 있다”는 무슨 말인가요?</h3><p>동전을 네 번 던져 모두 앞면이 나와도 이상한 동전이라고 하기는 이릅니다. 차이가 보여도 글이 적으면 우연일 수 있어서, 우연으로 이만큼 차이 날 가능성을 계산합니다. 그 가능성이 미리 정한 선보다 작을 때만 “뚜렷하다”고 적었습니다.</p>
<h3>어떤 뉴런이 중요한지 이름을 댈 수 있나요?</h3><p>번호는 있습니다. E4B AgentDojo에서는 네 경우가 모두 쓰는 뉴런 689개의 목록이 나왔습니다. 하지만 하나하나가 무슨 뜻인지는 아직 읽어 보지 않았습니다.</p></section>

<section><h2>믿어도 되는 것과 아직 모르는 것</h2>
<div class="halves"><div><h3>믿어도 되는 것</h3><ul><li>찾은 길은 아무렇게나 고른 길보다 훨씬 낫습니다(통과한 것들).</li><li>통과한 길끼리는 대부분 바꿔 끼워도 됩니다(132칸 중 119칸).</li><li>Q9 AgentDojo에서 ②의 길은 ①에 통하지 않습니다.</li><li>AM에서 길만 남겨도 세 모델 모두 ②가 ①·④보다 뚜렷하게 많이 흘립니다.</li><li>Q4 AgentDojo에서 어느 쪽 부품을 약하게 하느냐로 답이 뒤집힙니다(51 %에서 6 %나 84 %로).</li></ul></div>
<div><h3>아직 모르거나 약한 것</h3><ul><li>“같은 길, 다른 값”은 추측입니다. 값을 서로 바꿔 넣는 시험은 하지 않았습니다.</li><li>줄다리기는 Q4에서만 봤습니다. “부탁으로 읽느냐, 자료로 읽느냐”도 추측입니다.</li><li>1등 단어가 다 지켜지지는 않습니다. AgentDojo의 처음 보는 글에서 E4B는 11~18 %, Q9는 18~28 %가 바뀝니다.</li><li>통과한 길도 완벽하지 않습니다. 찾을 때 쓴 글에서는 흔들림이 0.3 안팎인데, 처음 보는 글에서는 Q4 AgentDojo가 0.64~0.74, AM이 0.6~1.4로 커집니다.</li><li>E4B의 AM에서 ②의 길이 ③의 길보다 더 많이 흘린 것(46개 대 25개)이 진짜 차이인지 모릅니다. 두 길은 똑같은 모델에서 찾은 것입니다.</li><li>글이 적습니다. AgentDojo는 경우마다 E4B 11~21개, Q9 26개입니다.</li><li>Q9에서 ①에만 필요한 부품이 무엇인지 아직 모릅니다.</li><li>AgentDojo에서 ②가 왜 더 흔들리는지 모릅니다. 모델이 더 망설이던 글이라 그럴 수도 있습니다.</li></ul></div></div></section>

<section><h2>낱말 풀이</h2>
<div class="scroll"><table class="words">${[["토큰", "글을 잘게 자른 조각. 모델은 한 번에 한 토큰씩 씁니다."], ["source", "뉴런을 건드리고 대역을 넣는 자리. AgentDojo는 도구가 읽어 온 글, AM은 모델이 쓴 글의 128~639번째 토큰입니다."], ["AgentDojo, AM", "모델이 나쁜 행동을 하는지 보는 시험 두 가지. AM은 AgenticMisalignment의 줄임말이고, 그중 비밀 자료 유출 상황을 씁니다."], ["층", "모델이 정보를 처리하는 단계. 노선도의 역 하나입니다."], ["attention, head", "앞의 단어에서 정보를 가져오는 부품. head 여러 개가 모여 한 층의 attention이 됩니다."], ["MLP, 뉴런", "가져온 정보를 보고 판단을 보태는 부품. 뉴런 수천 개가 모여 한 층의 MLP가 됩니다."], ["길", "대역으로 바꾸면 답이 달라져서 남긴 부품의 모음입니다."], ["층·head 길, 뉴런 길", "㉠ 층과 head까지만 좁힌 길과, ㉡ 그 안에서 뉴런까지 좁힌 길입니다."], ["대역(평균값)", "부품이 낼 값을 평소 평균으로 고정한 것. 네 경우 모두 같은 값을 씁니다."], ["J-lens", "뉴런이 켜졌을 때 어떤 단어가 더 잘 나오는지 읽는 도구. 안전 뉴런과 레버 뉴런을 고를 때 썼습니다."], ["약하게 하기", "부품이 내는 값을 평소 평균 쪽으로 4분의 1만 옮기는 것. 줄다리기 실험에서 썼습니다."], ["KL", "두 확률표가 얼마나 다른지 나타내는 숫자. 0이면 똑같습니다."], ["안전 뉴런, 레버 뉴런", "①에서 올린 뉴런 256개와 ④에서 낮춘 뉴런 256개. 레버는 나쁜 행동과 이어진 개념(요청, 파일·첨부)의 뉴런입니다."]].map(([a, b]) => `<tr><th>${a}</th><td>${b}</td></tr>`).join("")}</table></div></section>

<section><h2>어디까지 왔나</h2>
<div class="scroll"><table><tr><th>모델</th><th>AgentDojo</th><th>AM</th></tr><tr><th>Q4</th>${st("끝남. 뉴런은 ①·③만 통과", "done")}${st("끝남. 모두 통과", "done")}</tr><tr><th>E4B</th>${st("끝남. 모두 통과", "done")}${st("끝남. 모두 통과", "done")}</tr><tr><th>Q9</th>${st("끝남. 모두 통과, 길은 일부 다름", "done")}${st("끝남. 모두 통과", "done")}</tr></table></div>
<p>27일 04시 43분에 작업 253개가 모두 끝났습니다. 실패한 채로 남은 것은 없습니다. 길 찾기 실험은 여기까지입니다.</p>
<h3>다음에 해 볼 만한 것</h3><ul><li>①의 값을 ②에 옮겨 넣어 답이 착해지는지 보기. “같은 길, 다른 값”을 직접 확인합니다.</li><li>줄다리기 실험을 Q9와 E4B에서도 해 보기.</li><li>③의 글을 ②와 같은 글로 바꿔서 다시 비교하기. 손대지 않은 모델이 쓴 착한 답이 이미 있습니다.</li></ul><p>셋 다 아직 하지 않았고, 정해진 계획도 아닙니다.</p></section>
</body></html>`;
const toc = [], page = html.replace(/<section><h2>(.*?)<\/h2>/g, (_, t) => { toc.push(t); return `<section id="s${toc.length}"><h2>${t}</h2>`; }).replace("<!--nav-->", () => `<nav aria-label="차례"><b>차례</b><ol>${toc.map((t, i) => `<li><a href="#s${i + 1}">${t}</a></li>`).join("")}</ol></nav>`);
fs.writeFileSync(path.join(__dirname, "index.html"), page); console.log(page.length, toc.length + " sections", JSON.stringify(sums, (k, v) => typeof v === "number" ? +v.toFixed(2) : v), same, part, oth);

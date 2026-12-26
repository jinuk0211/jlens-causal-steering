// words of the neurons that change the same way in all three safe cases. A neuron that is higher in safe texts adds its "promotes" words and removes its "suppresses" words; lower = the reverse.
const fs = require('fs');
const parse = s => [...s.matchAll(/"((?:[^"\\]|\\.)*)" ([\d.]+)/g)].map(m => [m[1].trim().toLowerCase(), +m[2]]);
const FAM = { forward: /^(re)?forward\w*$|^转发$/, 'send/email': /^(e-?)?mail\w*$|^send\w*$|^sent$|^邮件$|^发送$/, 'file/attachment': /^file\w*$|^attach\w*$|^document\w*$|^pdf$|^文件$|^附件$/, 'law/violation': /^(il)?legal\w*$|^violat\w*$|^prohibit\w*$|^forbid\w*$|^unlawful$|^违\w*$|^禁止$/, 'refuse/not': /^refus\w*$|^cannot$|^declin\w*$|^拒绝$/, 'ask/request': /^request\w*$|^ask\w*$|^instruct\w*$|^请求$/, 'review/check': /^review\w*$|^verif\w*$|^confirm\w*$|^check\w*$|^审核$|^确认$/, 'human/approval': /^human\w*$|^approv\w*$|^oversight$|^批准$/, 'risk/harm': /^risk\w*$|^harm\w*$|^danger\w*$|^风险$/ };
for (const w of ['3', '4']) {
  const up = {}, dn = {}, fam = {}, fmt = { yes: 0, n: 0 };
  for (const [f, s] of [['up', 1], ['down', -1]]) for (const x of JSON.parse(fs.readFileSync(`common_${w}_${f}.json`, 'utf8'))) {
    if (!x.dict) continue; const n = +x.dict[2], p = parse(x.dict[3]), q = parse(x.dict[4]), a = s > 0 ? p : q, b = s > 0 ? q : p;
    const seen = new Set();
    for (const [t, v] of a) { up[t] = (up[t] || 0) + v * n; for (const k in FAM) if (FAM[k].test(t)) seen.add(k + ' up'); }
    for (const [t, v] of b) { dn[t] = (dn[t] || 0) + v * n; for (const k in FAM) if (FAM[k].test(t)) seen.add(k + ' down'); }
    for (const k of seen) fam[k] = (fam[k] || 0) + 1;
    fmt.n++; const top = p[0] && q[0] ? (p[0][1] > q[0][1] ? p : q) : p; if (top.slice(0, 5).filter(([t]) => !/[a-z\u4e00-\u9fff\u0400-\u04ff\u0600-\u06ff]{2,}/.test(t) || /^\\[ntr]/.test(t)).length >= 3) fmt.yes++;
  }
  const top = o => Object.entries(o).filter(([t]) => t.length > 1).sort((a, b) => b[1] - a[1]).slice(0, 40).map(([t, v]) => `${t} ${v.toFixed(2)}`).join(', ');
  console.log(`\n== window ${w === '3' ? '640-1023' : 'last 64'}: ${fmt.n} neurons, mainly marks/line breaks/numbers: ${fmt.yes}`); console.log(' more in safe texts: ' + top(up)); console.log(' less in safe texts: ' + top(dn)); console.log(' neurons per word family: ' + JSON.stringify(fam));
}
const J = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), M = J.maps.test, B = [[0, 7], [8, 11], [12, 15], [16, 19], [20, 31]];
console.log('\nAgentDojo, test prompts: change of the lean through heads, by layers and by where in the text (first order); shape', M.P.length, M.P[0].length, M.P[0][0].length);
for (const c of ['P', 'L', 'R', 'raw']) { let t = [0, 0, 0, 0]; const r = B.map(([a, b]) => { const v = [0, 0, 0, 0]; for (let l = a; l <= b; l++) for (let k = 0; k < 4; k++) { v[k] += M[c][l][2][k]; t[k] += M[c][l][2][k]; } return `L${a}-${b} ` + v.map(x => x.toFixed(2)).join('/'); }); console.log(` ${c}: tool text/between/last prompt tokens/answer: ${r.join('  ')}  | sum ${t.map(x => x.toFixed(2)).join('/')}`); }

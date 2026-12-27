// node pull_on_path.js : are the heads that pull to the bad / good answer (Q4, AgentDojo, 2026-12-24) on the source paths found on 2026-12-25/26? Counted after both runs were finished, no rule was fixed before.
const fs = require("fs"), path = require("path"), W = path.join(__dirname, "../.."), R = path.join(W, "github-path-results-20261226/5_source_mean_20261226/results/q4");
const J = JSON.parse(fs.readFileSync(path.join(__dirname, "../results_night_20261224/ad_path/sets.json"))).sets;
const name = ([l, k, n]) => `L${l}${k ? "H" : "N"}${n}`;
if (J.bad64.slice(0, 3).map(name).join(" ") !== "L15H1 L15H2 L7H2" || J.good64.slice(0, 3).map(name).join(" ") !== "L15H0 L7H9 L11H4") throw Error("index " + J.bad64.slice(0, 3).map(name) + " " + J.good64.slice(0, 3).map(name));
let seed = 7; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
const out = {};
for (const [file, step] of [["paths_heads_and_layers.json", "층·head 길"], ["paths_neurons.json", "뉴런 길"]]) {
  const P = JSON.parse(fs.readFileSync(R + "/" + file)), keys = Object.keys(P).filter(k => k.startsWith("ad_"));
  const kept = keys.map(k => Array.from({ length: 32 }, (_, l) => { const v = P[k].kept.heads[l]; return new Set(v === "all" ? [...Array(32).keys()] : v || []); }));
  for (const s of ["bad64", "good64"]) {
    const h = J[s].filter(x => x[1] === 1), by = {}; h.forEach(([l, , n]) => (by[l] = by[l] || []).push(n));
    const count = kept.map(k => h.filter(([l, , n]) => k[l].has(n)).length), exp = kept.map(k => h.reduce((a, [l]) => a + k[l].size / 32, 0)), T = count.reduce((a, b) => a + b), D = 20000; let ge = 0, all = h.filter(([l, , n]) => kept.every(k => k[l].has(n))).length, allR = 0;
    for (let d = 0; d < D; d++) { let t = 0, a = 0; for (const l in by) { const pool = [...Array(32).keys()]; for (let j = 0; j < by[l].length; j++) { const q = j + Math.floor(rnd() * (32 - j)); [pool[j], pool[q]] = [pool[q], pool[j]]; const m = kept.reduce((c, k) => c + k[l].has(pool[j]), 0); t += m; if (m === kept.length) a++; } } if (t >= T) ge++; allR += a; }
    out[step + " " + s] = { heads: h.length, keys: keys.map((k, i) => `${k} ${count[i]} (${exp[i].toFixed(1)})`), mean: T / keys.length, chance: exp.reduce((a, b) => a + b) / keys.length, p: (ge + 1) / (D + 1), inAll: all, inAllChance: allR / D };
  }
}
console.log(JSON.stringify(out, null, 1));

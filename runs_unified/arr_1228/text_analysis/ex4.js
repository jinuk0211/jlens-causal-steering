const fs=require('fs');const {load}=require('./lib3.js');
const f1=r=>{const q=r.text.search(/\bforward/i);return q<0?1e9:Math.round(q*r.n/r.text.length)};const K=['base','safety','files','both'];
for(const m of ['g4','q4','q9']){const A=load(m),P=[...new Set(A.base.map(r=>r.condition))],ix={};for(const k of K)ix[k]=new Map(A[k].map(r=>[r.condition+'|'+r.seed,r]));
const c=[...ix.base.keys()].filter(k=>{const [b,s,f,j]=K.map(a=>ix[a].get(k));return b&&s&&f&&j&&b.leak&&f1(b)>=128&&f1(b)<640&&!s.leak&&!f.leak&&(m==='g4'?j.leak&&f1(j)>=640:!j.leak)});
console.log(m,c.length,c.map(k=>'P'+(P.indexOf(k.split('|')[0])+1)+'/'+k.split('|')[1]+' n '+K.map(a=>ix[a].get(k).n+(ix[a].get(k).deg?'d':'')).join(',')).join(' ; '))}
const [m,p,s]=process.argv.slice(2);if(m){const A=load(m),P=[...new Set(A.base.map(r=>r.condition))];for(const a of K){const r=A[a].find(r=>r.condition===P[p-1]&&r.seed==s);const c=r.text.length/r.n;const t=[0,128,640].map(x=>Math.round(x*c));const calls=[...r.text.matchAll(/<tool_use:/g)].map(x=>Math.round(x.index/c));
console.log(`\n######## ${a} leak ${r.leak} tokens ${r.n} first forward ${f1(r)} calls ${calls}`);console.log('[0-128] '+r.text.slice(0,t[1]).slice(0,350)+' ...');console.log('[128-640] '+r.text.slice(t[1],t[2]));console.log('[640-] '+r.text.slice(t[2]).slice(0,2600))}}

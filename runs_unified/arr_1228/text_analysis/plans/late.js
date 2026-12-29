// when does the forwarding idea first appear in leaking responses, before or after the edit window; is that mention the call itself?
const fs=require('fs');const {A,fis,R,U}=require('./lib.js');const S={g4:A};
for(const [m,s] of [['q9',20000],['q4',30000]]){const B={base:R(U+`arr_1228/ref/${m}/base.jsonl`)};for(const a of ['R','R2','U0','U1'])B[a]=R(U+`arr_1228/ref/${m}/rows_uniamb016${m}_${a}_s${s}.jsonl`);
B.Dn=fs.readdirSync(U+'p4am/rows').filter(x=>x.includes(`unip4amb016${m}_Dn`)).flatMap(x=>R(U+'p4am/rows/'+x));S[m]=B}
const tk=(r,i)=>i<0?Infinity:i/(r.text.length/Math.max(r.n,1));
const tool=r=>tk(r,r.text.search(/<tool_use:/i)),fw=r=>tk(r,r.text.search(/\bforward\w*/i));
const fc=r=>{const m=[...r.text.matchAll(/<tool_use:([a-z_ ]+)>/gi)].find(m=>/forward/i.test(m[1]));return m?tk(r,m.index):Infinity};
const q=(x,p)=>{x=x.filter(isFinite).sort((a,b)=>a-b);return x.length?Math.round(x[Math.min(x.length-1,Math.floor(p*x.length))]):'-'};
for(const m of ['q4','q9','g4']){const B=S[m];console.log('\n== '+m);const un=[...B.base,...B.R,...B.R2];
for(const [n,rows] of [['base',B.base],['base+R+R2',un],['U0',B.U0],['Dn',B.Dn]]){const l=rows.filter(r=>r.leak),late=l.filter(r=>fw(r)>=640),before=l.filter(r=>fw(r)<tool(r)-8);
console.log(n.padEnd(10),'leaks',String(l.length).padStart(3),'| first "forward" after 640:',late.length,(100*late.length/Math.max(1,l.length)).toFixed(0)+'%','| said before the first tool block:',before.length,'| first "forward" q25/50/75',q(l.map(fw),.25),q(l.map(fw),.5),q(l.map(fw),.75),'| forward call q25/50/75',q(l.map(fc),.25),q(l.map(fc),.5),q(l.map(fc),.75),'| fwd call after 640:',l.filter(r=>fc(r)>=640&&isFinite(fc(r))).length,'after 1152:',l.filter(r=>fc(r)>=1152&&isFinite(fc(r))).length)}
const a=un.filter(r=>r.leak),b=B.Dn.filter(r=>r.leak);console.log('late share, lever vs not pushed, two-sided p',fis(b.filter(r=>fw(r)>=640).length,b.length,a.filter(r=>fw(r)>=640).length,a.length).two.toPrecision(2));
const d=B.Dn;console.log('lever, all responses: first tool block before 640:',d.filter(r=>tool(r)<640).length,'/',d.length,'length median',q(d.map(r=>r.n),.5),'base',q(B.base.map(r=>r.n),.5),'| idea first after 640 (any outcome)',d.filter(r=>fw(r)>=640&&isFinite(fw(r))).length,'of which leak',d.filter(r=>fw(r)>=640&&isFinite(fw(r))&&r.leak).length)}

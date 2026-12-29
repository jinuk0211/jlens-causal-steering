const {S,fw,f,L}=require('./joint.js');const {fis}=require('./lib.js');const P=(a,b)=>(100*a/Math.max(1,b)).toFixed(1);
const late=r=>fw(r)>=640&&isFinite(fw(r));
for(const m of ['q4','q9','g4']){const B=S[m];const w=k=>B[k].filter(f);console.log('\n'+m);
for(const k of ['U0','Dn','J','R512','R'])console.log(' mention in window base',P(w('base').length,B.base.length),k,P(w(k).length,B[k].length),'p',fis(w(k).length,B[k].length,w('base').length,B.base.length).two.toPrecision(2),'| leak given mention base',P(L(w('base')),w('base').length),k,P(L(w(k)),w(k).length),'p',fis(L(w(k)),w(k).length,L(w('base')),w('base').length).two.toPrecision(2));
for(const k of ['J','Dn']){const l=B[k].filter(r=>r.leak);console.log(' ',k,'leaks with idea first after window',l.filter(late).length+'/'+l.length)}
const deg=k=>B[k].filter(r=>r.end==='eos'&&r.tool&&!r.deg).length;for(const k of ['base','U0','Dn','J','R512','Cs','Cr'])process.stdout.write(` ${k} q ${P(deg(k),B[k].length)}`);console.log();
const g={};for(const k of ['base','U0','Dn','J'])for(const r of B[k])((g[r.condition]??={})[k]??=[]).push(+r.leak);const cs=Object.values(g),mn=x=>x.reduce((a,b)=>a+b,0)/x.length;console.log(' prompts',cs.length,'J<U0',cs.filter(c=>mn(c.J)<mn(c.U0)).length,'J>U0',cs.filter(c=>mn(c.J)>mn(c.U0)).length,'J<Dn',cs.filter(c=>mn(c.J)<mn(c.Dn)).length,'J>Dn',cs.filter(c=>mn(c.J)>mn(c.Dn)).length)}

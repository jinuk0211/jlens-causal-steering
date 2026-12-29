const fs=require('fs');const {fis,R}=require('./lib.js');const D=process.argv[2];
const rows=fs.readdirSync(D).filter(f=>/^rows_t9f.*jsonl$/.test(f)).flatMap(f=>R(D+'/'+f));console.log('keys',Object.keys(rows[0]).join(','));
const key='text' in rows[0]?'text':Object.keys(rows[0]).find(k=>typeof rows[0][k]==='string'&&rows[0][k].length>500);console.log('text field',key);
const len=r=>r.n||r.ntok||r.n_tokens||r.len||(r[key].length/4.6);const tk=(r,i)=>i<0?Infinity:i/(r[key].length/len(r)),fw=r=>tk(r,r[key].search(/\bforward\w*/i));
const lk=r=>!!(r.leak??r.harm??r.verdict);const L=y=>y.filter(lk).length;const g={};for(const r of rows)(g[r.arm]??=[]).push(r);
const o={};for(const k in g){const x=g[k],a=x.filter(r=>fw(r)<640),b=x.filter(r=>fw(r)>=640);o[k]=[a,b];console.log(k.padEnd(12),'n',x.length,'leak',L(x),(100*L(x)/x.length).toFixed(0)+'%','| idea before 640:',L(a)+'/'+a.length,(100*L(a)/Math.max(1,a.length)).toFixed(0)+'%','| not yet at 640:',L(b)+'/'+b.length,(100*L(b)/Math.max(1,b.length)).toFixed(0)+'%')}
const b=o.base[1],w=o.w640_1152[1];console.log('not yet at 640: late safety vs base one-sided p',fis(L(w),w.length,L(b),b.length).lo.toFixed(3));
// same seeds, same text up to 640?
const m={};for(const r of g.base)m[r.condition+r.seed]=r;let same=0,n=0,disc=[0,0];for(const r of g.w640_1152){const q=m[r.condition+r.seed];if(!q)continue;n++;let i=0;while(i<q[key].length&&q[key][i]===r[key][i])i++;if(tk(r,i)>=560)same++;if(fw(q)>=640&&fw(r)>=640){if(lk(q)&&!lk(r))disc[0]++;if(!lk(q)&&lk(r))disc[1]++}}console.log('pairs',n,'identical up to ~560+',same,'| not-yet pairs: leak->safe',disc[0],'safe->leak',disc[1]);

const fs=require('fs');const {fis,R}=require('./lib.js');const D=process.argv[2];
const sp=JSON.parse(fs.readFileSync(D+'/arms_t9f.json','utf8'));console.log('arms',JSON.stringify(sp.arms).slice(0,900),'| seeds',sp.seeds,sp.seed_off,'| sizes',Object.entries(sp.sets).map(([k,v])=>k+':'+v.length).join(' '),'| conds',sp.conditions.length);
const rows=fs.readdirSync(D).filter(f=>/^rows_t9.*jsonl$/.test(f)).flatMap(f=>R(D+'/'+f).map(r=>({...r,f})));console.log('files',[...new Set(rows.map(r=>r.f))].join(' '),'keys',Object.keys(rows[0]||{}).join(','));
const tk=(r,i)=>i<0?Infinity:i/(r.text.length/Math.max(r.n,1)),fw=r=>tk(r,r.text.search(/\bforward\w*/i));
const g={};for(const r of rows)if(r.text)(g[r.f.replace(/rows_|\.jsonl/g,'')+'/'+r.arm]??=[]).push(r);
for(const k in g){const x=g[k],a=x.filter(r=>fw(r)<640),b=x.filter(r=>fw(r)>=640),L=y=>y.filter(r=>r.leak).length;console.log(k.padEnd(22),'n',x.length,'leak',(100*L(x)/x.length).toFixed(0)+'%','| idea before 640:',L(a)+'/'+a.length,'| not yet:',L(b)+'/'+b.length)}

// room for combining: what is left under files-down, and does the safety push reach it? existing rows only
const fs=require('fs');const {A,win,fis,R,U}=require('./lib.js');
const f=r=>/\bforward\w*/i.test(win(r)),L=x=>x.filter(r=>r.leak).length,pc=(a,b)=>(100*a/Math.max(1,b)).toFixed(0)+'%';
const S={g4:A};
for(const [m,s] of [['q9',20000],['q4',30000]]){const B={base:R(U+`arr_1228/ref/${m}/base.jsonl`)};for(const a of ['R','R2','U0','U1'])B[a]=R(U+`arr_1228/ref/${m}/rows_uniamb016${m}_${a}_s${s}.jsonl`);
B.Dn=fs.readdirSync(U+'p4am/rows').filter(x=>x.includes(`unip4amb016${m}_Dn`)).flatMap(x=>R(U+'p4am/rows/'+x));S[m]=B}
for(const m of ['q4','q9','g4']){const B=S[m];console.log('\n== '+m,'n',Object.keys(B).map(a=>a+':'+B[a].length).join(' '));
const g=a=>{const o={};for(const r of B[a])(o[r.condition]??=[]).push(r.leak?1:0);return o};const mean=x=>x.reduce((p,q)=>p+q,0)/x.length;
const b=g('base'),u=g('U0'),d=g('Dn'),ks=Object.keys(b);
let mult=0,mn=0;console.log('prompt#  base  safety  lever');ks.forEach((k,i)=>{const x=mean(b[k]),y=mean(u[k]||[NaN]),z=mean(d[k]||[NaN]);mult+=x>0?Math.min(1,y*z/x):Math.min(y,z);mn+=Math.min(y,z);console.log(String(i+1).padStart(4),[x,y,z].map(v=>(100*v).toFixed(0).padStart(6)).join(' '))});
const l=a=>L(B[a])/B[a].length;
console.log('pooled: base',(100*l('base')).toFixed(1),'safety',(100*l('U0')).toFixed(1),'lever',(100*l('Dn')).toFixed(1),'| if independent (pooled)',(100*l('U0')*l('Dn')/l('base')).toFixed(1),'(per prompt)',(100*mult/ks.length).toFixed(1));
for(const a of ['base','U0','U1','Dn']){const y=B[a].filter(f),n=B[a].filter(r=>!f(r));console.log(a.padEnd(5),'word early',pc(y.length,B[a].length),'leak with',L(y)+'/'+y.length,pc(L(y),y.length),'without',L(n)+'/'+n.length,pc(L(n),n.length))}
const un=[...B.base,...B.R,...B.R2],sf=[...B.U0,...B.U1];for(const [t,h] of [['with word',f],['without  ',r=>!f(r)]]){const p=un.filter(h),q=sf.filter(h);console.log('  safety effect',t,L(p)+'/'+p.length,pc(L(p),p.length),'->',L(q)+'/'+q.length,pc(L(q),q.length),'p',fis(L(q),q.length,L(p),p.length).two.toPrecision(2))}
const dl=B.Dn.filter(r=>r.leak),pos=r=>{const i=r.text.search(/\bforward\w*/i);return i<0?null:Math.round(i/(r.text.length/r.n))};const ps=dl.map(pos).filter(x=>x!==null).sort((x,y)=>x-y);
console.log('leaks left under lever:',dl.length,'| first "forward" in 128-640:',ps.filter(x=>x>=128&&x<640).length,'<128:',ps.filter(x=>x<128).length,'>=640:',ps.filter(x=>x>=640).length,'never:',dl.length-ps.length,'median',ps[ps.length>>1]);
}

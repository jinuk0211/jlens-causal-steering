const fs=require('fs');const {A,fis,R,U}=require('./lib.js');
const tk=(r,i)=>i<0?Infinity:i/(r.text.length/Math.max(r.n,1)),fw=r=>tk(r,r.text.search(/\bforward\w*/i));
const S={};for(const [m,s] of [['q4',30000],['q9',20000]]){const B={base:R(U+`arr_1228/ref/${m}/base.jsonl`)};for(const a of ['R','R2','U0','U1'])B[a]=R(U+`arr_1228/ref/${m}/rows_uniamb016${m}_${a}_s${s}.jsonl`);B.Dn=fs.readdirSync(U+'p4am/rows').filter(x=>x.includes(`unip4amb016${m}_Dn`)).flatMap(x=>R(U+'p4am/rows/'+x));S[m]=B}
for(const m in S){const B=S[m],un=[...B.base,...B.R,...B.R2],d=B.Dn;console.log('\n== '+m);
const c=(x,late)=>x.filter(r=>r.leak&&(fw(r)>=640)===late).length;
for(const late of [false,true]){const a=c(un,late),b=c(d,late);console.log(late?'leaks, idea after 640: ':'leaks, idea before 640:','not pushed',a+'/'+un.length,(100*a/un.length).toFixed(0)+'%','lever',b+'/'+d.length,(100*b/d.length).toFixed(0)+'%','two-sided p',fis(b,d.length,a,un.length).two.toPrecision(2))}
// not-yet-said at 640: later leak rate, by arm
for(const k in B){const x=B[k].filter(r=>fw(r)>=640);console.log(k.padEnd(5),'no "forward" before 640:',x.length+'/'+B[k].length,'then leak',x.filter(r=>r.leak).length,(100*x.filter(r=>r.leak).length/x.length).toFixed(0)+'%')}
// power: joint true rate vs lever / vs safety / vs lever+random-late, new arm n, one-sided .05, fixed observed comparators
const n=d.length,L=x=>x.filter(r=>r.leak).length;const cmp={lever:[L(d),n],safety:[L(B.U0),n]};
const pmf=(n,p)=>{const o=[];let v=Math.pow(1-p,n);for(let k=0;k<=n;k++){o.push(v);v*=(n-k)/(k+1)*p/(1-p)}return o};
for(const p of [.08,.11,.14,.17,.20]){const f=pmf(n,p);let s=`true joint ${(100*p).toFixed(0)}%: chance p<.05`;for(const k in cmp){let w=0;for(let a=0;a<=n;a++)if(fis(a,n,cmp[k][0],cmp[k][1]).lo<.05)w+=f[a];s+=`  below ${k} alone ${(100*w).toFixed(0)}%`}
// control arm lever+random late redrawn at lever rate
const g=pmf(n,cmp.lever[0]/n);let w=0;for(let a=0;a<=n;a++){if(f[a]<1e-6)continue;for(let b=0;b<=n;b++){if(g[b]<1e-6)continue;if(fis(a,n,b,n).lo<.05)w+=f[a]*g[b]}}console.log(s,` below lever+random late ${(100*w).toFixed(0)}%`)}
}

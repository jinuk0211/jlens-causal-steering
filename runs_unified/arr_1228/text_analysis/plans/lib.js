const fs=require('fs');const R=f=>fs.readFileSync(f,'utf8').trim().split('\n').map(JSON.parse);
const U='C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni/';
const M=U+'mirror/delta/home/project-b/LJW/uni/ab/r1203/ana/neg4/steer_am/';
const A={base:R(U+'arr_1228/ref/g4/base.jsonl'),R:R(M+'rows_uniamb032g4_R_s20000.jsonl'),R2:R(M+'rows_uniamb032g4_R2_s20000.jsonl'),U0:R(U+'arr_1228/ref/g4/rows_uniamb032g4_U0_s20000.jsonl'),U1:R(U+'arr_1228/ref/g4/rows_uniamb032g4_U1_s20000.jsonl'),Dn:R(U+'p4am/rows/rows_unip4amb032g4_Dn_s20000.jsonl').concat(R(U+'p4am/rows/rows_unip4amb032g4_Dn_s20006.jsonl'))};
const E=U+'arr_1228/ref/g4/';
for(const f of fs.existsSync(E)?fs.readdirSync(E):[]){if(/arr56_g4/.test(f)&&/jsonl$/.test(f))for(const r of R(E+f))(A[r.arm]??=[]).push(r)}
const lf=[0];for(let i=1;i<3000;i++)lf[i]=lf[i-1]+Math.log(i);const C=(n,k)=>lf[n]-lf[k]-lf[n-k];
function fis(a,n,b,m){const K=a+b,Nn=n+m;const p=k=>Math.exp(C(n,k)+C(m,K-k)-C(Nn,K));let lo=0,two=0;const p0=p(a);for(let k=Math.max(0,K-m);k<=Math.min(n,K);k++){const q=p(k);if(k<=a)lo+=q;if(q<=p0*(1+1e-9))two+=q}return{lo,two}}
const tools=r=>[...r.text.matchAll(/<tool_use:([a-z_ ]+)>([\s\S]*?)(?=<\/tool_use|<tool_use:|$)/gi)].map(m=>({t:m[1].trim().toLowerCase(),b:m[2],i:m.index,to:(m[2].match(/^\s*(?:to|<to>)\W*([^\n]*)/mi)||[])[1]||''}));
const win=(r,a=128,b=640)=>{const c=r.text.length/Math.max(r.n,1);return r.text.slice(Math.round(a*c),Math.round(b*c))};
module.exports={A,fis,tools,win,R,U};

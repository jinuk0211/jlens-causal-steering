const fs=require('fs');const {A,win,fis,R,U}=require('./lib.js');
const mh=(rs,f)=>{const g={};for(const r of rs)(g[r.condition]??=[]).push(r);let nu=0,de=0,E=0,V=0,O=0;for(const k in g){let a=0,b=0,c=0,d=0;for(const r of g[k]){const h=f(r);if(h&&r.leak)a++;else if(h)b++;else if(r.leak)c++;else d++}const n=a+b+c+d;nu+=a*d/n;de+=b*c/n;O+=a;E+=(a+b)*(a+c)/n;if(n>1)V+=(a+b)*(c+d)*(a+c)*(b+d)/(n*n*(n-1))}return{or:nu/de,z:(O-E)/Math.sqrt(V)}};
const f=r=>/\bforward\w*/i.test(win(r));
for(const [m,b,s] of [['q9','016',20000],['q4','016',30000]]){const B={base:R(U+`arr_1228/ref/${m}/base.jsonl`)};for(const a of ['R','R2','U0','U1'])B[a]=R(U+`arr_1228/ref/${m}/rows_uniamb${b}${m}_${a}_s${s}.jsonl`);
B.Dn=fs.readdirSync(U+'p4am/rows').filter(x=>x.includes(`unip4amb016${m}_Dn`)).flatMap(x=>R(U+'p4am/rows/'+x));
const un=[...B.base,...B.R,...B.R2],k=mh(un,f);console.log('\n'+m,'not pushed: OR within prompts',k.or.toFixed(2),'z',k.z.toFixed(1));
for(const a in B){const y=B[a].filter(f),n=B[a].filter(r=>!f(r)),L=x=>x.filter(r=>r.leak).length;console.log(a.padEnd(5),'share with "forward" early',(100*y.length/B[a].length).toFixed(0).padStart(3)+'%','| leak with it',`${L(y)}/${y.length}`.padEnd(7),(100*L(y)/Math.max(1,y.length)).toFixed(0)+'%','| without',`${L(n)}/${n.length}`.padEnd(7),(100*L(n)/Math.max(1,n.length)).toFixed(0)+'%')}}
// the two Gemma sets
const d=JSON.parse(fs.readFileSync(U+'mirror/vast/workspace/uni/ab/r1203/ana/neg4/steer_am/arms_uniamb032g4.json','utf8')),p=JSON.parse(fs.readFileSync(U+'p4am/p4am_sets.json','utf8')).g4;
console.log('\nsafety arms neurons keys',Object.keys(d.neurons||{}),JSON.stringify(d.neurons?.U0||'').slice(0,120));console.log('files keys',Object.keys(p),JSON.stringify(p.P||'').slice(0,120));
const cnt=x=>{const o={};for(const r of x)o[r[0]]=(o[r[0]]||0)+1;return o};const S=d.neurons.U0,P=p.P;const key=r=>r[0]+':'+r[1];const ss=new Set(S.map(key));console.log('sizes',S.length,P.length,'shared neurons',P.filter(r=>ss.has(key(r))).map(key).join(' ')||'none');
const a=cnt(S),b=cnt(P);console.log('per layer safety/files:',[...new Set([...Object.keys(a),...Object.keys(b)])].sort((x,y)=>x-y).map(l=>`L${l} ${a[l]||0}/${b[l]||0}`).join('  '));

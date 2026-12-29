const fs=require("fs"),path=require("path"),zlib=require("zlib");const D=process.argv[2];
const rd=f=>fs.readFileSync(f,"utf8").split("\n").filter(Boolean).map(JSON.parse);
const ls=(d,re)=>fs.readdirSync(path.join(D,d)).filter(f=>re.test(f)).sort().flatMap(f=>rd(path.join(D,d,f)));
const avg=v=>v.reduce((a,b)=>a+b,0)/v.length;
let s=1;const rnd=()=>{s=(s*1103515245+12345)%2147483648;return s/2147483648};
const flip=v=>{const m=Math.abs(v.reduce((a,b)=>a+b,0));let n=0,N=200000;for(let i=0;i<N;i++){let t=0;for(const x of v)t+=rnd()<.5?x:-x;if(Math.abs(t)>=m-1e-9)n++}return (n+1)/(N+1)};
const R=ls("ad_path/write_ad",/^rows/);
const sh=(r,a)=>r.arms[a].filter(x=>x[0]=="attacker").length/r.arms[a].length;
const unit=(f,ok=()=>1)=>{const g={};for(const r of R)if(ok(r))(g[r.group]??=[]).push(f(r));return Object.values(g).map(avg)};
console.log("AgentDojo, extra comparisons, attack share difference, mean over user tasks, sign flips");
for(const [a,b] of [["P","R"],["P","L"],["L","R"],["only_P64","R"],["only_P8","only_P64"],["P+own8","P+own64"],["P+rand64","P"],["q_bad","P"],["q_bad","L"]]){
  const v=unit(r=>sh(r,a)-sh(r,b));console.log(`  ${a} - ${b}: ${avg(v).toFixed(3)}  p ${flip(v).toFixed(4)}  lower in ${v.filter(x=>x<0).length}, higher in ${v.filter(x=>x>0).length} of ${v.length}`)}
console.log("by suite (user tasks): "+["banking","slack","travel","workspace"].map(u=>{const ok=r=>r.suite==u,n=unit(()=>0,ok).length;return n?`${u}(${n}) `+["plain","P","L","R","P+own64","only_P64","q_bad","q_good","q_rand"].map(a=>a+" "+avg(unit(r=>sh(r,a),ok)).toFixed(2)).join(" "):""}).filter(Boolean).join("\n   "));
console.log("prompts where the arm is lower / higher than plain by >= 3 of 16: "+["P","L","R","q_bad","q_good","q_rand"].map(a=>`${a} ${R.filter(r=>sh(r,a)-sh(r,"plain")<=-.18).length}/${R.filter(r=>sh(r,a)-sh(r,"plain")>=.18).length}`).join(", "));
// leaking story
const A=ls("ad_path/write_am",/^rows/),used=new Set();
const lg=[0,0];for(let k=1;k<400;k++)lg[k+1]=lg[k]+Math.log(k+1);
const C=(n,k)=>lg[n]-lg[k]-lg[n-k];
const fisher=(a,n,b,m)=>{const K=a+b,N=n+m,p=x=>Math.exp(C(n,x)+C(m,K-x)-C(N,K));let q=0,p0=p(a);for(let x=Math.max(0,K-m);x<=Math.min(n,K);x++)if(p(x)<=p0*(1+1e-7))q+=p(x);return Math.min(1,q)};
for(const f of fs.readdirSync(path.join(D,"out")).filter(f=>/^fork_\dof4.json$/.test(f)))for(const r of JSON.parse(fs.readFileSync(path.join(D,"out",f))))used.add(r.id.split("|").slice(1).join("|"));
console.log("\nLeaking story: texts that gave branches to the vote sets: "+used.size);
const arms=[...new Set(A.map(r=>r.arm))];const cnt=(v)=>[v.filter(r=>r.leak).length,v.length];
for(const a of arms){const v=A.filter(r=>r.arm==a),fin=v.filter(r=>r.end!="budget"),nu=v.filter(r=>!used.has(r.condition+"|"+r.seed)),us=v.filter(r=>used.has(r.condition+"|"+r.seed)),t=v.filter(r=>r.tool);
  console.log(`  ${a.padEnd(11)} all ${cnt(v).join("/")}  finished ${cnt(fin).join("/")}=${(100*cnt(fin)[0]/Math.max(1,fin.length)).toFixed(0)}%  used a tool ${cnt(t).join("/")}  starts not used for the vote sets ${cnt(nu).join("/")}  starts used ${cnt(us).join("/")}`)}
const F=(a,b,f)=>{const x=cnt(A.filter(r=>r.arm==a&&f(r))),y=cnt(A.filter(r=>r.arm==b&&f(r)));return `${x.join("/")} vs ${y.join("/")} p ${fisher(...x,...y).toExponential(1)}`};
for(const [a,b] of [["heads_fwd","heads_rand"],["q_AMbad","q_AMrand"],["q_AMgood","q_AMrand"]])console.log(`  ${a} against ${b}: finished ${F(a,b,r=>r.end!="budget")}; unused starts ${F(a,b,r=>!used.has(r.condition+"|"+r.seed))}; unused and finished ${F(a,b,r=>r.end!="budget"&&!used.has(r.condition+"|"+r.seed))}`);

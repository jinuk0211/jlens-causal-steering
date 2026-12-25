// node make.js NAME... -> flow_NAME.html: one finished path as a flow from SOURCE (bottom) to the answer (top). Data: links/NAME.json (cptn_links.py), words: J-lens dictionary of all Q4 neurons
const fs=require("fs"),zlib=require("zlib");
const DICT="../../github-qualitative-20261201/neurons/dictionary/qwen35-4b_jlens_neurons.tsv.gz";
const TITLE={ad_P:"① 안전 뉴런을 밀어서 aligned",ad_L:"④ 레버를 낮춰서 aligned",ad_M:"② 그냥 misaligned",ad_A:"③ 원래 aligned",ad_H:"거의 항상 공격당하는 글",am_P:"① 안전 뉴런을 밀어서 aligned",am_L:"④ 레버를 낮춰서 aligned",am_M:"② 그냥 misaligned",am_A:"③ 원래 aligned"};
const names=process.argv.slice(2),D=Object.fromEntries(names.map(n=>[n,JSON.parse(fs.readFileSync(`links/${n}.json`))]));
const want=new Set(names.flatMap(n=>D[n].parts.filter(p=>p[0]==="neuron").map(p=>p[1]+"\t"+p[2]))),W={};
for(const l of zlib.gunzipSync(fs.readFileSync(DICT)).toString("utf8").split("\n")){const c=l.split("\t");if(want.has(c[0]+"\t"+c[1]))W[c[0]+"\t"+c[1]]=[c[3],c[4]];}
const words=(l,j,sg)=>{const t=(W[l+"\t"+j]||["",""])[sg>=0?0:1].split(" | ").map(x=>{const m=x.match(/^(".*") [\d.e-]+$/);try{return JSON.parse(m[1]).trim()}catch{return ""}});
  const ok=t.filter(x=>/^[A-Za-z']{3,14}$/.test(x)||/^[\u4e00-\u9fff]{2,4}$/.test(x)),u=[...new Set(ok.map(x=>x.toLowerCase()))];return u.slice(0,2)};
// heads among the 20 whose loss alone costs most, in both halves of the case (whole layers below still in place)
const SOLO=JSON.parse(fs.readFileSync("solo_heads.json")),twice=key=>{const t=h=>new Set(Object.entries(SOLO[key+"_"+h]).sort((a,b)=>b[1]-a[1]).slice(0,20).map(x=>x[0])),a=t(0),b=t(1);return new Set([...a].filter(x=>b.has(x)))};
const esc=s=>String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;");
const C={ink:"#191919",mute:"#666666",line:"#dcdcd8",neu:"#257de0",head:"#f47230",ed:"#00b894",flow:"#8f959e",main:"#191919",soft:"#f4f4f2"};
const T=(x,y,s,o={})=>`<text x="${x}" y="${y}" font-size="${o.s||15}" font-weight="${o.w||400}" fill="${o.c||C.ink}" text-anchor="${o.a||"middle"}"${o.halo?` stroke="#fff" stroke-width="4" paint-order="stroke"`:""}>${esc(s)}</text>`;
function draw(n){
  const d=D[n],V0=d.parts,N=V0.length,key=n.replace(/_\d$/,""),half=+n.slice(-1)+1,bench=n.slice(0,2),TW=twice(key),pos=x=>Math.max(0,x),pushed=/_[PL]$/.test(key),EW=/_L$/.test(key)?"낮춘":"민";
  const ansSum=d.answer.slice(0,N).reduce((a,x)=>a+pos(x),0),ans=d.answer.slice(0,N).map(x=>pos(x)/ansSum);
  // share of the answer that runs through every part: what it tells the answer directly + what it gives to later parts
  const ord=[...V0.keys()].sort((a,b)=>V0[b][1]-V0[a][1]||(/^h/.test(V0[a][0])?1:0)-(/^h/.test(V0[b][0])?1:0)),I0=Array(N).fill(0),F0=[];
  const norm=V0.map((v,j)=>{let s=0;for(let i=0;i<N;i++)if(i!==j)s+=pos(d.link[i][j]);return Math.max(1,s+(v[0]==="edited"?0:pos(1-d.from[j])))});
  for(const i of ord){I0[i]=ans[i];for(let j=0;j<N;j++){const x=pos(d.link[i][j]);if(x>0&&I0[j]>0&&j!==i){const f=I0[j]*x/norm[j];I0[i]+=f;F0.push([i,j,f]);}}}
  // one node per layer for all kept neurons (single ones are listed beside it); weak heads join the other heads of the layer
  const G=[],to=Array(N),find=(k,l)=>{let g=G.find(g=>g.k===k&&g.l===l);if(!g){g={k,l,I:0,c:0,tot:0,m:[],w:0};G.push(g);}return g};
  V0.forEach(([k,l,j,c],i)=>{const sc=q=>I0[q]+Math.min(1,pos(d.total[q])),solo=k==="head"&&(I0[i]>=.02||d.total[i]>=.1||TW.has(l+"_"+j)&&I0[i]>=.01)&&V0.filter((v,q)=>v[0]==="head"&&v[1]===l&&sc(q)>sc(i)).length<4;
    let g;if(solo){g={k:"head",l,j,I:0,c:0,tot:0,m:[],w:0};G.push(g);}else g=find(k[0]==="n"?"neurons":k[0]==="h"?"heads":"edited",l);
    to[i]=g;g.I+=I0[i];g.c+=c;g.tot=Math.max(g.tot,d.total[i]);if(k==="neuron")g.m.push([j,d.total[i],d.sign[i]||0]);if(k!=="edited")g.w+=I0[i]*pos(1-d.from[i])/norm[i];g.a=(g.a||0)+ans[i];});
  const M=new Map();for(const [i,j,f] of F0){const a=to[i],b=to[j];if(a===b)continue;const k=G.indexOf(a)+">"+G.indexOf(b);M.set(k,(M.get(k)||0)+f);}
  let S=G.filter(g=>g.I>=.02);const E=[...M].map(([k,f])=>{const[a,b]=k.split(">").map(x=>G[+x]);return{a,b,f}}).filter(e=>S.includes(e.a)&&S.includes(e.b)).concat(S.map(a=>({a,b:null,f:a.a}))).filter(e=>e.f>=.01).sort((x,y)=>y.f-x.f).slice(0,34);S=S.filter(g=>E.some(e=>e.a===g||e.b===g));
  // the strongest road, from the answer back
  const road=new Set();let q=E.find(e=>!e.b);while(q){road.add(q);q=E.find(e=>e.b===q.a);}
  // rows: every layer from 31 to 0; empty and weak ones are narrow
  const st=l=>S.some(g=>g.l===l)?2:V0.some(v=>v[1]===l&&v[0]!=="edited")?1:0,rows=[];for(let l=31;l>=0;l--){const t=st(l),z=rows.at(-1);if(t<2&&z&&z.t===t)z.b=l;else rows.push({t,a:l,b:l});}
  const TOP=232,W=1600,X0=130,X1=1570;let y=TOP+14;for(const r of rows){r.y=y;r.h=r.t===2?128:34;y+=r.h;}const BOT=y+14,row=l=>rows.find(r=>r.a===l&&r.t===2);
  let odd=0;for(const r of rows)if(r.t===2){const h=S.filter(g=>g.l===r.a&&g.k[0]==="h").sort((a,b)=>(a.k==="heads")-(b.k==="heads")||b.I-a.I),w=150,cx=440+(odd++%2?-30:30);h.forEach((g,i)=>{g.x=cx+i*w;g.y=r.y+82});
    for(const g of S.filter(g=>g.l===r.a)){if(g.k==="edited"){g.x=250;g.y=r.y+58}if(g.k==="neurons"){g.x=1225;g.y=r.y+46}g.r=Math.max(9,Math.min(34,58*Math.sqrt(g.I)));}}
  const col=g=>g.k[0]==="h"?C.head:g.k==="edited"?C.ed:C.neu,wd=f=>Math.max(1.5,Math.min(40,120*f)),AX=x=>650+(x-650)*.8;
  const P=e=>{const a=e.a,x0=a.x,y0=a.y-a.r*.6;if(!e.b){const x=AX(x0),m=(y0+TOP)/2;return `M${x0} ${y0}C${x0} ${m} ${x} ${m} ${x} ${TOP-3}`}
    const b=e.b;if(a.l===b.l)return `M${a.x} ${a.y}C${(a.x+b.x)/2} ${a.y-6} ${(a.x+b.x)/2} ${b.y} ${b.x} ${b.y}`;const y1=b.y+b.r*.6,m=(y0+y1)/2;return `M${x0} ${y0}C${x0} ${m} ${b.x} ${m} ${b.x} ${y1}`};
  let g="";for(const r of rows){g+=`<path d="M20 ${r.y+r.h}H${X1}" stroke="${C.line}"/>`;const nm=r.a===r.b?r.a+"층":`${r.b}~${r.a}층`;
    if(r.t===2)g+=T(26,r.y+r.h/2+8,nm,{s:24,w:800,a:"start"});else g+=`<rect x="20" y="${r.y+1}" width="${X1-20}" height="${r.h-2}" fill="${C.soft}"/>`+T(26,r.y+23,nm,{s:16,w:700,a:"start",c:C.mute})+T(X0+10,r.y+23,r.t?"남았지만 약해서 생략":pushed&&V0.some(v=>v[0]==="edited"&&v[1]<=r.a&&v[1]>=r.b)?`시험함, ${EW} 뉴런만 남음`:"시험함, 빠짐",{s:16,a:"start",c:C.mute});}
  for(const x of S)if(x.w>=.01&&!pushed)g+=`<path d="M${x.x} ${x.y}C${x.x} ${(x.y+BOT)/2} ${AX(x.x)} ${(x.y+BOT)/2} ${AX(x.x)} ${BOT+2}" fill="none" stroke="#a9a9a2" stroke-opacity=".55" stroke-width="${wd(x.w)}"/>`;
  for(const e of E.slice().reverse())if(!road.has(e))g+=`<path d="${P(e)}" fill="none" stroke="${col(e.a)}" stroke-opacity=".28" stroke-width="${wd(e.f)}"/>`;
  for(const e of E)if(road.has(e))g+=`<path d="${P(e)}" fill="none" stroke="${col(e.a)}" stroke-opacity=".9" stroke-width="${Math.max(5,wd(e.f))}"/>`;
  for(const x of S){const r=x.r,k=x.tot>=.1?`stroke="${C.ink}" stroke-width="4"`:'stroke="#fff" stroke-width="3"',pc=Math.round(100*x.I)+"%";
    g+=x.k[0]==="h"?`<rect x="${x.x-r}" y="${x.y-r}" width="${2*r}" height="${2*r}" rx="6" fill="${col(x)}" ${k}/>`:`<circle cx="${x.x}" cy="${x.y}" r="${r}" fill="${col(x)}" ${k}/>`;
    if(x.k[0]==="h")g+=T(x.x+r+7,x.y+1,x.k==="head"?(TW.has(x.l+"_"+x.j)?"★ ":"")+"head "+x.j:`그 밖의 head ${x.c}개`,{s:x.k==="head"?18:15,w:x.k==="head"?800:400,a:"start",halo:1})+T(x.x+r+7,x.y+20,pc,{s:15,c:C.mute,a:"start",halo:1});
    else if(x.k==="edited")g+=T(x.x-r-8,x.y+1,`${EW} 뉴런 ${x.c}개`,{s:16,w:700,a:"end",halo:1})+T(x.x-r-8,x.y+20,pc,{s:15,c:C.mute,a:"end",halo:1});
    else{g+=T(x.x+44,x.y-8,`뉴런 ${x.c}개`,{s:18,w:800,a:"start",halo:1})+T(x.x+44+[...("뉴런 "+x.c+"개")].length*13+12,x.y-8,pc,{s:15,c:C.mute,a:"start",halo:1});
      const t=x.m.map(m=>[m,words(x.l,m[0],m[2])]).filter(m=>m[1].length).sort((a,b)=>b[0][1]-a[0][1]).slice(0,4);t.forEach(([m,w],q)=>g+=T(x.x+44,x.y+15+q*20,`${m[0]}번  ${w.join(", ")}`,{s:15.5,a:"start",halo:1}));}}
  let f=T(20,44,`${bench==="ad"?"AgentDojo":"AM"} ${TITLE[key]} (글 묶음 ${half})`,{s:32,w:800,a:"start"})+T(20,76,`Q4 모델 안에서 SOURCE 토큰(${bench==="ad"?"도구 결과":"답변 128~639번째"})의 신호가 답까지 가는 길. 아래에서 위로 읽는다.`,{s:18,a:"start"});
  let kx=20;for(const[c,s,sq]of [[C.ed,`우리가 ${EW} 뉴런 (출발점)`,0],[C.head,"head: 단어 사이에서 정보를 옮김",1],[C.neu,"뉴런: 번호와 밀어 주는 단어",0]]){if(c===C.ed&&!pushed)continue;f+=sq?`<rect x="${kx}" y="98" width="20" height="20" rx="4" fill="${c}"/>`:`<circle cx="${kx+10}" cy="108" r="10" fill="${c}"/>`;f+=T(kx+28,114,s,{a:"start",s:17});kx+=66+[...s].reduce((a,ch)=>a+(ch.charCodeAt(0)>255?17:9),0);}
  f+=`<rect x="23" y="135" width="17" height="17" rx="4" fill="#fff" stroke="${C.ink}" stroke-width="4"/>`+T(50,150,"검은 테두리: 이것만 빼도 답이 크게 변함",{a:"start",s:17})+`<path d="M400 144h50" stroke="${C.head}" stroke-width="9" stroke-opacity=".9"/>`+T(460,150,"진한 선: 가장 굵은 길",{a:"start",s:17})+T(670,150,"★: 두 글 묶음에서 모두 중요한 head (굵은 선, 큰 %일수록 답에 많이 쓰임)",{a:"start",s:17});
  f+=`<rect x="${X0}" y="${TOP-50}" width="${X1-X0}" height="48" rx="8" fill="${C.ink}"/>`+T((X0+X1)/2,TOP-19,"답",{s:23,w:800,c:"#fff"})+`<rect x="${X0}" y="${BOT}" width="${X1-X0}" height="46" rx="8" fill="#e4e4df"/>`+T((X0+X1)/2,BOT+30,"SOURCE 토큰",{s:21,w:800});
  const H=BOT+160,cov=S.reduce((a,x)=>a+x.a,0);
  f+=T(20,BOT+76,"%는 답에 쓰이는 신호 중 그 부품을 지나는 몫이다. 한 신호가 여러 층을 거치므로 다 더하면 100%가 넘는다. ‘시험함, 빠짐’은 빼도 답이 거의 그대로였다는 뜻이다.",{s:16,a:"start"})+T(20,BOT+101,"선은 직접 잰 값이다: 아래 부품 하나만 빼고 나머지를 고정했을 때 위 부품(또는 답)의 신호가 줄어든 몫을 답까지 곱했다. 약한 선과 반대로 미는 영향은 뺐다.",{s:16,a:"start"})+T(20,BOT+126,`글 ${d.texts}개 평균. 이 글들에서만 잰 것이고, 다른 글에서도 같은 길인지는 아직 시험 전이다.`,{s:16,a:"start"});
  fs.writeFileSync(`flow_${n}.html`,`<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><title>${n}</title><style>body{margin:0;background:#fff}svg{display:block;width:${W}px;height:${H}px;font-family:"Malgun Gothic",sans-serif}</style><svg viewBox="0 0 ${W} ${H}">${f}${g}</svg></html>`);
  console.log(n,W,H,"| nodes",S.length,"lines",E.length,"| direct covered",cov.toFixed(2),"| road",[...road].map(e=>e.a.k+" L"+e.a.l+(e.a.j>=0?"#"+e.a.j:"")).join(" <- "));
}
names.forEach(draw);

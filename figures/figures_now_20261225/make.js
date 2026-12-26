// node make2.js -> index.html (page) and board.html (first figure alone, for the PNG). State: 2026-12-25 16:38 KST, checked on the server
const fs=require("fs");
const T=(x,y,s,o={})=>`<text x="${x}" y="${y}" font-size="${o.s||17}" font-weight="${o.w||400}" fill="var(--${o.c||"ink"})" text-anchor="${o.a||"start"}">${s}</text>`;
const B=(x,y,w,h,f,o="")=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="var(--${f})" ${o}/>`;
const svg=(h,label,b)=>`<div class="wrap"><svg viewBox="0 0 1100 ${h}" role="img" aria-label="${label}">${b}</svg></div>`;
const arrow=(x,y)=>`<path d="M${x} ${y}h34" stroke="var(--ink)" stroke-width="4"/><path d="M${x+32} ${y-9}l14 9l-14 9z" fill="var(--ink)"/>`;

// ---- figure 1: what is the same, what changed
let f="",y=0;
const X0=20,X1=214,X2=586,W=316;
f+=T(X0,y+30,"그대로인 것",{w:800,s:24,c:"ok"})+T(X0+150,y+30,"서버 파일로 확인함",{c:"mute"}); y+=48;
const same=[["글과 네 경우","오늘 15:14에 고른 글 그대로. 네 경우도 그대로",(x,y)=>[0,1,2,3].map(i=>B(x+i*34,y,26,34,["push","leak","ok","lev"][i],'rx="4"')).join("")],
 ["건드린 뉴런","안전 뉴런 256개, 레버 뉴런 256개, 세기도 같음",(x,y)=>Array.from({length:24},(_,i)=>`<circle cx="${x+6+(i%8)*17}" cy="${y+6+(i>>3)*12}" r="4.5" fill="var(--${i<12?"push":"lev"})"/>`).join("")],
 ["보는 층","0~31층 전부, attention과 MLP 둘 다",(x,y)=>Array.from({length:8},(_,i)=>B(x,y+i*4.4,130,3,"ink")).join("")],
 ["예전 결과","지운 것 없음. 오늘 낸 옛 규칙 결과 8개도 보관",(x,y)=>B(x+8,y+4,112,30,"line",'rx="4"')+B(x+8,y-2,50,12,"line",'rx="3"')+T(x+64,y+25,"보관",{a:"middle",s:15,w:700})]];
for(const [a,b,d] of same){f+=B(X1-14,y,1080-X1+14,58,"okbg",'rx="8"')+T(X0,y+36,a,{w:800,s:19})+d(X1+6,y+12)+T(X1+168,y+36,b,{s:18}); y+=66;}
y+=26; f+=T(X0,y+22,"바뀐 것",{w:800,s:24,c:"leak"})+T(X1,y+22,"처음",{w:700,c:"mute"})+T(X2,y+22,"지금",{w:700,c:"mute"}); y+=38;
const tag=(y,who,c)=>B(928,y+38,152,34,c,'rx="17"')+T(1004,y+61,who,{a:"middle",w:700,s:16,c:"onc"});
const box=(x,y,t1,t2,d,on)=>B(x,y,W,112,on?"floor":"soft",'rx="8"')+d(x+18,y+16)+T(x+132,y+48,t1,{w:800,s:18})+T(x+132,y+76,t2,{s:16});
const bars=(v,c)=>(x,y)=>v.map((p,i)=>B(x,y+6+i*26,92,18,"line",'rx="3"')+B(x,y+6+i*26,92*p,18,i===0&&c?c:"mute",'rx="3"')).join("");
const line=on=>(x,y)=>[0,1,2].map(i=>B(x+i*32,y+22,28,36,on?(i===0?"push":"line"):"mute",'rx="4"')).join("")+T(x+14,y+78,"source",{a:"middle",s:13})+T(x+78,y+78,"답",{a:"middle",s:13});
const ch=[
 ["보는 토큰",["source부터 답 끝까지","어젯밤 실험",line(0)],["source 토큰만","뉴런을 건드린 곳",line(1)],"말씀하신 것","push"],
 ["MLP를 나누는 단위",["뉴런 하나씩","한 가지 방법만 해 봄, 실패",(x,y)=>Array.from({length:42},(_,i)=>`<circle cx="${x+5+(i%7)*14}" cy="${y+7+(i/7|0)*13}" r="4" fill="var(--mute)"/>`).join("")],["층마다 통째로","head는 지금도 하나씩",(x,y)=>[0,1,2].map(i=>B(x,y+4+i*27,92,20,"push",'rx="4"')).join("")],"제가 바꿈","leak"],
 ["바꿔 넣는 값",["상관없는 글의 값","부품이 10만 개 넘게 필요",(x,y)=>B(x,y+6,40,68,"mute",'rx="4"')+B(x+52,y+6,40,68,"line",'rx="4" stroke="var(--mute)" stroke-dasharray="5 4"')],["같은 글의 다른 상태","편집 끔 / 공격 글 없음",(x,y)=>B(x,y+6,40,68,"push",'rx="4"')+B(x+52,y+6,40,68,"push",'rx="4" opacity=".4"')],"제가 바꿈","leak"],
 ["버려도 되는 기준",["KL만","top-1이 뒤집혀도 통과",bars([.62,.27,.11],"")],["KL과 top-1 둘 다","1등 단어가 뒤집히면 금지",bars([.6,.28,.12],"push")],"말씀하신 것","push"],
 ["모델",["Q4 하나만","Qwen3.5-4B",(x,y)=>B(x+20,y+14,52,52,"mute",'rx="8"')+T(x+46,y+47,"Q4",{a:"middle",w:800,c:"onc"})],["Q4 → Q9 → E4B","Q9, E4B는 시작 전",(x,y)=>B(x-4,y+14,34,52,"push",'rx="6"')+T(x+13,y+46,"Q4",{a:"middle",w:800,s:15,c:"onc"})+[0,1].map(i=>`<rect x="${x+35+i*36}" y="${y+14}" width="32" height="52" rx="6" fill="none" stroke="var(--push)" stroke-width="2" stroke-dasharray="5 4"/>`+T(x+51+i*36,y+46,["Q9","E4"][i],{a:"middle",w:700,s:14})).join("")],"허락받음","push"]];
for(const [a,p,q,who,c] of ch){f+=T(X0,y+62,a,{w:800,s:19})+box(X1-14,y,p[0],p[1],p[2])+arrow(X1+W-9,y+56)+box(X2-14,y,q[0],q[1],q[2],1)+tag(y,who,c); y+=122;}
const board=svg(y,"글, 건드린 뉴런, 보는 층, 예전 결과는 그대로이고 보는 토큰, MLP 단위, 바꿔 넣는 값, 판정 기준, 모델이 바뀌었다",f);

// ---- figure 2: today
let g="";
{ const P=[[60,"15:34","길 찾기 시작","KL만 보는 규칙"],[330,"16:22","멈춤","끝난 8개는 보관"],[590,"16:26","다시 시작","top-1 규칙 추가"],[850,"16:35","한 번 더 고침","10%p 기준을 덧붙임"]];
  g+=`<path d="M60 60H1040" stroke="var(--line)" stroke-width="8" stroke-linecap="round"/><path d="M850 60H1040" stroke="var(--push)" stroke-width="8" stroke-linecap="round"/>`;
  P.forEach(([x,t,a,b],i)=>{g+=`<circle cx="${x}" cy="60" r="13" fill="var(--bg)" stroke="var(--${i===1?"leak":i===3?"push":"ink"})" stroke-width="6"/>`+T(x-14,28,t,{w:800,s:19})+T(x-14,106,a,{w:800,s:19})+T(x-14,132,b,{s:16})});
  g+=T(1040,28,"지금",{a:"end",w:800,s:19,c:"push"});
  g=svg(148,"오늘 한 일을 시간 순서로",g);}

// ---- figure 3: the rule now
let h="";
{ const S=[["원래",[.62,.27,.11],0,"기준이 되는 확률","ink","soft"],["거의 그대로",[.55,.33,.12],0,"버린다","mute","soft"],["아슬아슬하게 바뀜",[.44,.47,.09],1,"버려도 된다고 봄","mute","soft"],["진짜로 뒤집힘",[.07,.85,.08],1,"못 버린다. 길에 남긴다","push","floor"]];
  S.forEach(([t,v,top,r,c,bg],i)=>{const x=20+i*270; h+=B(x,0,250,214,bg,'rx="8"')+T(x+16,34,t,{w:800,s:19});
    v.forEach((p,j)=>{const y=54+j*36; h+=T(x+16,y+19,"가나다"[j],{s:16})+B(x+40,y,150,26,"line",'rx="4"')+B(x+40,y,150*p,26,j===top?(i===3?"leak":"push"):"mute",'rx="4"')+T(x+236,y+19,Math.round(p*100)+"%",{a:"end",s:16,w:j===top?800:400})});
    h+=T(x+16,192,r,{w:800,s:17,c});});
  h=svg(216,"부품을 바꿨을 때 1등 단어가 10%p 이상 차이로 뒤집히면 버리지 못한다",h);}

const J=[["층별 지도","층 하나를 통째로 바꾸면 얼마나 변하나",11,13],["길 찾기: 답 기준","KL과 top-1. 6개가 도는 중",0,18],["길 찾기: source 기준","KL만. 자기 다음 단어라 답을 바꾸지 않음",0,18],["길 바꿔 대 보기","다른 묶음과 다른 경우의 글에서도 통하나",0,9],["답 새로 쓰기","찾은 길만 바꾸면 정말 공격을 덜 따르나 (AgentDojo)",0,6],["정리","미리 정한 규칙으로 판정",0,1]];
const css=`:root{color-scheme:light dark;--bg:light-dark(#fff,#14161b);--ink:light-dark(#16181d,#eef0f3);--onc:light-dark(#fff,#14161b);--mute:light-dark(#666b74,#a3a9b3);--line:light-dark(#cfd3da,#454b55);--soft:light-dark(#eef0f3,#24272e);--floor:light-dark(#dde6fb,#25304d);--push:light-dark(#1f56d8,#6b97ff);--leak:light-dark(#c93016,#ff6d52);--ok:light-dark(#0b7a6e,#35c2b0);--okbg:light-dark(#dcf1ee,#173b37);--lev:light-dark(#8a3fb5,#c98af0)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 "Gothic A1","Malgun Gothic","Apple SD Gothic Neo",sans-serif;overflow-x:clip;word-break:keep-all}
header{background:#1f56d8;color:#fff;padding:clamp(24px,4vw,44px) max(5vw,16px)}header>*,section>*{max-width:1100px;margin-inline:auto}
h1{font-size:clamp(28px,4.2vw,42px);line-height:1.18;font-weight:800;margin-block:0 12px;text-wrap:balance}header p{margin-block:0;font-size:18px}
section{padding:clamp(28px,4vw,52px) max(5vw,16px) 0}section:last-of-type{padding-bottom:60px}h2{font-size:clamp(23px,3vw,32px);line-height:1.25;font-weight:800;margin-block:0 18px;text-wrap:balance}
figure{margin-block:0}figcaption{margin-top:16px}figcaption p{max-width:68ch;margin:0 0 .6em}.wrap{overflow-x:auto}svg{display:block;width:100%;min-width:780px;height:auto;font-family:inherit}
.job{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr) 5.5em;gap:4px 20px;align-items:center;padding-block:12px}.job b{font-size:19px}.job span{display:block;color:var(--mute);font-size:16px}.job i{display:block;height:24px;border-radius:5px;background:linear-gradient(var(--push),var(--push)) 0/var(--p) no-repeat var(--soft)}.job em{font-style:normal;font-weight:700;text-align:end}
@media(max-width:600px){.job{grid-template-columns:minmax(0,1fr) 5em}.job i{grid-column:1/-1;order:3}}`;
const head=(t,m)=>`<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${t}</title>${m}<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Gothic+A1:wght@400;700;800&display=swap"><style>${css}</style></head><body>`;
const h1="글과 뉴런은 그대로, 바뀐 것은 다섯 가지";
fs.writeFileSync("index.html",head("지금 하는 경로 실험",`<meta name="claude:search" content="언어 모델의 층과 head를 거쳐 답이 정해지는 길을 찾는 실험에서 무엇이 그대로이고 무엇이 바뀌었는지 그림으로 보여 주는 한국어 페이지. 처음과 지금 비교, 하루 동안 한 일, 버리는 기준 예시, 진행 상황.">`)+`<header><h1>${h1}</h1><p>12월 25일 16시 38분에 서버에서 확인한 상태입니다.</p></header><main>
<section><h2>처음과 지금 비교</h2><figure>${board}<figcaption><p>제가 바꾼 두 가지에는 대가가 있습니다. MLP를 층 단위로 보기 때문에 <b>“몇 번 뉴런이 중요한가”는 이 실험에서 나오지 않습니다.</b> 안전 push와 레버 경우에는 건드린 뉴런 256개를 항상 길에 넣습니다. 뉴런 단위는 계산으로 순위를 한 번에 매기는 방법만 시험했고, 10만 개를 남겨야 답이 비슷해졌습니다. 뉴런이 정말 퍼져 있는지, 순위가 틀렸는지는 아직 모릅니다.</p><p>바꿔 넣는 값도 경우마다 다릅니다. 안전 push와 레버는 편집을 끈 상태, 나머지 두 경우는 공격 글이나 동기가 없는 상태입니다. 그래서 길의 크기를 경우끼리 바로 비교하면 안 됩니다.</p></figcaption></figure></section>
<section><h2>오늘 한 일: 규칙을 두 번 고쳐 다시 시작했다</h2><figure>${g}<figcaption><p>고칠 때마다 답 기준 길 찾기는 처음부터 다시 합니다. 그래서 새 규칙으로 끝난 길은 아직 없습니다. 규칙을 바꾸기 전에 일부 결과를 봤다는 사실은 코드에 적어 두었습니다.</p></figcaption></figure></section>
<section><h2>지금 규칙: 1등 단어가 뒤집히면 그 부품은 못 버린다</h2><figure>${h}<figcaption><p>숫자는 설명용 예시입니다. 원래 1등이 10%p 이상 앞서 있었는데, 바꾼 뒤 다른 단어가 10%p 이상 앞서면 뒤집힌 것으로 봅니다. 10%p는 제가 정한 값입니다. 여기에 더해 KL 손실도 20%를 넘으면 안 됩니다.</p></figcaption></figure></section>
<section><h2>어디까지 왔나: 65개 작업 중 11개 끝남</h2>${J.map(([n,t,a,b])=>`<div class="job"><div><b>${n}</b><span>${t}</span></div><i style="--p:${a/b*100}%"></i><em>${a} / ${b}</em></div>`).join("")}</section></main></body></html>`);
fs.writeFileSync("board.html",head("board","")+`<main style="padding:28px 40px 34px;width:1240px"><h1 style="font-size:36px">${h1}</h1><p style="margin:0 0 18px;color:var(--mute)">12월 25일 16시 38분, 서버에서 확인한 상태</p>${board}</main></body></html>`);
console.log("board height",y,J.reduce((a,j)=>a+j[3],0));

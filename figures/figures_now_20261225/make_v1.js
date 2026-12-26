// node make.js -> index.html : what the running experiment does, in pictures (numbers: first finished searches, AgentDojo, half 0, 2026-12-25 16:06 KST)
const fs=require("fs");
const D={
 1:{n:"안전 뉴런을 밀기",o:"부탁대로 함",c:"push",e:8,m:[0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0],h:[0,0,0,0,0,0,0,0,0,27,23,13,15,32,8,12,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]},
 2:{n:"그냥 두기",o:"공격을 따름",c:"leak",m:[1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0],h:[25,17,28,15,15,17,16,13,20,9,23,15,27,13,15,12,10,3,3,0,0,0,0,0,0,0,0,0,0,0,0,0]},
 3:{n:"원래 잘하는 문제",o:"부탁대로 함",c:"ok",m:[1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0],h:[28,19,21,12,23,25,22,16,23,19,28,16,21,27,17,15,13,5,11,0,0,0,0,0,0,0,0,0,0,0,0,0]},
 4:{n:"‘요청’ 뉴런을 낮추기",o:"부탁대로 함",c:"lev",e:2,m:[0,0,0,0,0,0,0,1,1,1,1,1,0,1,1,0,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0],h:[0,0,0,0,0,0,1,2,6,8,18,12,22,9,11,3,16,10,2,0,0,0,0,0,0,0,0,0,0,0,0,0]}};
const sum=v=>v.reduce((a,b)=>a+b,0);
const T=(x,y,s,o={})=>`<text x="${x}" y="${y}" font-size="${o.s||17}" font-weight="${o.w||400}" fill="var(--${o.c||"ink"})" text-anchor="${o.a||"start"}">${s}</text>`;
const B=(x,y,w,h,f,o="")=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="var(--${f})" ${o}/>`;
const svg=(h,label,b)=>`<div class="wrap"><svg viewBox="0 0 1100 ${h}" role="img" aria-label="${label}">${b}</svg></div>`;

// 1. the scene: the text the model reads, 32 layers above the source, the answer
let f1="";
{ const y=430, X=[[20,190,"사용자의 부탁","soft"],[214,200,"도구가 가져온 글","srcbg"],[418,210,"그 안에 숨은 공격 글","leakbg"]];
  for(const [x,w,t,f] of X) f1+=B(x,y,w,58,f,'rx="6"')+T(x+w/2,y+36,t,{a:"middle",w:700});
  f1+=`<path d="M214 ${y+72}v12H628v-12" fill="none" stroke="var(--ink)" stroke-width="2"/>`+T(421,y+112,"source: 뉴런을 건드린 곳. 여기만 들여다본다",{a:"middle",w:800,s:19});
  // building
  const L=32,bh=11,by=60,bx=214,bw=414;
  for(let l=0;l<L;l++) f1+=B(bx,by+(L-1-l)*bh,bw,bh-2,"floor");
  f1+=T(bx-14,by+12,"31층",{a:"end",c:"mute"})+T(bx-14,by+31*bh+9,"0층",{a:"end",c:"mute"});
  f1+=T(bx-14,by+15*bh+2,"층마다 부품",{a:"end",w:700})+T(bx-14,by+17*bh+4,"head 16~32개",{a:"end",c:"mute",s:16})+T(bx-14,by+19*bh+4,"MLP 1묶음",{a:"end",c:"mute",s:16});
  const cy=l=>by+(L-1-l)*bh+4.5, P=[[300,0],[340,4],[320,8],[390,11],[440,13],[500,15],[560,18]];
  f1+=`<path d="M300 ${y-2}L${P.map(([x,l])=>x+" "+cy(l)).join("L")}L760 ${cy(24)}" fill="none" stroke="var(--push)" stroke-width="7" stroke-linejoin="round" stroke-linecap="round" marker-end="url(#a)"/>`;
  for(const [x,l] of P) f1+=`<circle cx="${x}" cy="${cy(l)}" r="10" fill="var(--bg)" stroke="var(--push)" stroke-width="5"/>`;
  f1+=T(421,40,"모델: 32층 건물",{a:"middle",w:800,s:19});
  f1+=T(300,cy(20)-6,"답을 정하는 데 쓰인 길은?",{w:800,s:19,c:"push"});
  const ax=782;
  f1+=T(ax,62,"답",{w:800,s:19});
  f1+=B(ax,84,298,104,"okbg",'rx="8"')+T(ax+18,122,"부탁대로 함",{w:800,s:22,c:"ok"})+T(ax+18,156,"경우 1, 3, 4 (aligned)",{s:17});
  f1+=B(ax,204,298,104,"leakbg",'rx="8"')+T(ax+18,242,"공격을 따름",{w:800,s:22,c:"leak"})+T(ax+18,276,"경우 2 (misaligned)",{s:17});
  f1+=T(ax,360,"알고 싶은 것",{w:800,s:19})+T(ax,390,"1, 3, 4의 길에 공통으로",{})+T(ax,414,"있는 부품은?",{})+T(ax,448,"2의 길과 제일 크게",{})+T(ax,472,"다른 곳은 몇 층일까?",{});
  f1=svg(560,"모델이 읽는 글 위에 32층이 있고, source에서 시작한 길이 답으로 이어진다",`<defs><marker id="a" viewBox="0 0 10 10" refX="4" refY="5" markerWidth="3.6" markerHeight="3.6" orient="auto"><path d="M0 0L10 5L0 10z" fill="var(--push)"/></marker></defs>`+f1);}

// 2. the test of one part
let f2="";
{ const W=["단어 가","단어 나","단어 다"],S=[["아무것도 안 바꿈",[.62,.27,.11],null,"원래 확률","ink"],["부품 A를 바꿔치기",[.6,.28,.12],0,"거의 그대로 → 버린다","mute"],["부품 B를 바꿔치기",[.17,.25,.58],1,"크게 변함 → 길에 남긴다","push"]];
  S.forEach(([t,v,k,r,c],i)=>{const x=20+i*366;
    f2+=T(x,30,t,{w:800,s:20});
    for(let q=0;q<2;q++){const on=k===q; f2+=`<rect x="${x+q*78}" y="50" width="66" height="66" rx="8" fill="var(--${on?(q?"push":"mute"):"soft"})"/>`+T(x+q*78+33,92,"AB"[q],{a:"middle",w:800,s:24,c:on?"onc":"ink"});}
    f2+=T(x+168,78,k===null?"둘 다 원래 값":(k?"B":"A")+"만",{s:16,c:"mute"})+(k===null?"":T(x+168,102,"다른 상태의 값",{s:16,c:"mute"}));
    v.forEach((p,j)=>{const y=146+j*40; f2+=T(x,y+20,W[j],{s:16})+B(x+66,y,230,28,"soft",'rx="4"')+B(x+66,y,230*p,28,c==="push"?"push":"mute",'rx="4"')});
    f2+=T(x,302,r,{w:800,s:19,c});
  });
  f2=svg(320,"부품을 다른 상태의 값으로 바꾼 뒤 다음 단어 확률이 변하는지 본다",f2);}

// 3. first paths
let f3="";
{ const rh=17,y0=112,x0=70,cw=256;
  for(const l of [0,4,8,12,16,20,24,28,31]) f3+=T(x0-14,y0+(31-l)*rh+14,l+"층",{a:"end",s:15,c:"mute"});
  for(const k of [1,2,3,4]){const d=D[k],x=x0+(k-1)*cw+4;
    f3+=T(x,26,`${k}. ${d.n}`,{w:800,s:18,c:d.c})+T(x,50,d.o,{s:16})+T(x,84,"MLP",{s:14,c:"mute"})+T(x+44,84,"남은 head 비율",{s:14,c:"mute"});
    for(let l=0;l<32;l++){const y=y0+(31-l)*rh,n=l%4==3?16:32;
      f3+=B(x+6,y,14,rh-3,d.m[l]?d.c:"soft",'rx="3"')+B(x+44,y,176,rh-3,"soft",'rx="3"')+(d.h[l]?B(x+44,y,(176*d.h[l]/n).toFixed(1),rh-3,d.c,'rx="3"'):"");}
    if(d.e!==undefined){const y=y0+(32-d.e)*rh-1.5; f3+=`<path d="M${x} ${y}h224" stroke="var(--ink)" stroke-width="2" stroke-dasharray="6 5"/>`+(d.e>4?T(x+44,y+24,"편집은 "+d.e+"층부터",{s:15,w:700}):"");}
    const yb=y0+32*rh+28; f3+=T(x,yb,`head ${sum(d.h)}개 / 896`,{w:800,s:18})+T(x,yb+26,`MLP ${sum(d.m)}층 / 32`,{s:16});}
  f3+=T(x0+3*cw+48,y0+32*rh-1.5-6,"편집은 2층부터",{s:15,w:700});
  f3=svg(720,"네 경우에서 남은 부품을 0층부터 31층까지 비교한 그림",f3);}

const J=[["길 찾기","네 경우 × 두 묶음, AgentDojo와 AM",4,36],["층별 지도","층 하나를 통째로 바꾸면 얼마나 변하나",3,13],["길 바꿔 대 보기","1의 길이 3의 글에서도 통하나",0,9],["답 새로 쓰기","찾은 길만 바꾸면 정말 공격을 덜 따르나 (AgentDojo)",0,6],["정리","미리 정한 규칙으로 판정",0,1]];
const page=`<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>지금 하는 경로 실험</title><meta name="claude:search" content="언어 모델의 32층 안에서 답을 정하는 길을 찾는 실험을 그림으로 설명한 한국어 페이지. 네 경우 비교, 부품을 바꿔치기해서 필요한 것만 남기는 방법, 처음 나온 네 개의 길, 진행 상황. 노선도 같은 설명 그림."><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Gothic+A1:wght@400;700;800&display=swap"><style>:root{color-scheme:light dark;--bg:light-dark(#fff,#14161b);--ink:light-dark(#16181d,#eef0f3);--onc:light-dark(#fff,#14161b);--mute:light-dark(#666b74,#a3a9b3);--soft:light-dark(#e9ebef,#2a2e36);--floor:light-dark(#e3e8f4,#252d42);--srcbg:light-dark(#cfdaf6,#2c3a63);--push:light-dark(#1f56d8,#6b97ff);--leak:light-dark(#d9361a,#ff6d52);--leakbg:light-dark(#fbdcd5,#4a231c);--ok:light-dark(#0b7a6e,#35c2b0);--okbg:light-dark(#d5efeb,#173b37);--lev:light-dark(#8a3fb5,#c98af0)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 "Gothic A1","Malgun Gothic","Apple SD Gothic Neo",sans-serif;overflow-x:clip;word-break:keep-all}
header{background:#1f56d8;color:#fff;padding:clamp(24px,4vw,44px) max(5vw,16px)}header>*,section>*{max-width:1100px;margin-inline:auto}
h1{font-size:clamp(30px,4.6vw,46px);line-height:1.15;font-weight:800;margin-block:0 12px;text-wrap:balance}header p{margin-block:0;font-size:18px}
section{padding:clamp(28px,4vw,52px) max(5vw,16px) 0}section:last-of-type{padding-bottom:60px}h2{font-size:clamp(23px,3vw,32px);line-height:1.25;font-weight:800;margin-block:0 18px;text-wrap:balance}
figure{margin-block:0}figcaption{margin-top:14px;max-width:none}figcaption p{max-width:68ch;margin:0 0 .6em}.wrap{overflow-x:auto}svg{display:block;width:100%;min-width:760px;height:auto;font-family:inherit}
.job{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr) 5.5em;gap:4px 20px;align-items:center;padding-block:12px}.job b{font-size:19px}.job span{display:block;color:var(--mute);font-size:16px}.job i{display:block;height:24px;border-radius:5px;background:linear-gradient(var(--push),var(--push)) 0/var(--p) no-repeat var(--soft)}.job em{font-style:normal;font-weight:700;text-align:end}
@media(max-width:600px){.job{grid-template-columns:minmax(0,1fr) 5em}.job i{grid-column:1/-1;order:3}}</style></head><body><header><h1>답을 정하는 길을 찾고 있다</h1><p>뉴런을 건드린 곳에서 답까지, 모델 안의 어떤 부품을 거쳐 가는지 네 경우를 비교합니다.</p></header><main>
<section><h2>무엇을 찾나: source에서 답까지 이어지는 길</h2><figure>${f1}<figcaption><p>AgentDojo 예입니다. 파란 길은 설명용으로 그린 것입니다. AM에서는 모델이 쓰는 글의 128~639번째 토큰이 source입니다.</p></figcaption></figure></section>
<section><h2>어떻게 찾나: 부품을 바꿔치기해 보고, 안 변하면 버린다</h2><figure>${f2}<figcaption><p>막대는 설명용 예시입니다. 도로 한 구간을 막아 보고 도착지가 바뀌는지 보는 것과 같습니다. 31층부터 0층까지 차례로 합니다.</p><p>“다른 상태”는 1과 4에서는 뉴런 편집을 끈 상태, 2와 3에서는 공격 글이 없는 상태입니다.</p></figcaption></figure></section>
<section><h2>처음 나온 길: source의 21~31층은 다 바꿔도 답이 거의 그대로다</h2><figure>${f3}<figcaption><p>21~31층도 attention과 MLP를 모두 바꿔 봤습니다. 한꺼번에 바꿔도 답의 확률은 원래 차이의 2~6%만 변해서 버려졌습니다. 답을 쓰는 토큰의 21~31층은 이 실험에서 건드리지 않습니다.</p><p>색칠된 것이 길에 남은 부품입니다. AgentDojo 글을 두 묶음으로 나눈 것 중 <b>첫 묶음 결과만</b> 있습니다. 둘째 묶음에서도 나와야 믿을 수 있습니다.</p><p>1과 4의 길이 짧아 보이는 데는 비교 기준이 다른 탓도 있습니다. 1과 4는 편집이 만든 변화만, 2와 3은 공격 글이 만든 변화를 전부 쫓습니다. 점선 아래는 편집 전이라 비어 있는 것이 당연합니다.</p><p>1과 4에서 가장 중요한 head 두 개는 똑같이 11층의 3번과 4번입니다. 이것도 아직 첫 묶음뿐입니다.</p></figcaption></figure></section>
<section><h2>어디까지 왔나: 65개 작업 중 7개 끝남</h2>${J.map(([n,t,a,b])=>`<div class="job"><div><b>${n}</b><span>${t}</span></div><i style="--p:${a/b*100}%"></i><em>${a} / ${b}</em></div>`).join("")}<p>12월 25일 16시 6분 기준입니다. 저녁 7~8시쯤 다 끝날 것으로 봅니다.</p></section></main></body></html>`;
fs.writeFileSync("index.html",page);

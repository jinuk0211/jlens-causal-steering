// 새 결과 그림 다섯 장: 네 경우 비교(out4) + head 64개 막기(out64). node make.js [N] -> page.html / figN.html
const fs=require('fs');
const BL=JSON.parse(fs.readFileSync('../delta_20261224/out4/blocks.json'));
const avg=a=>{a=a.filter(x=>x!=null&&isFinite(x));return a.reduce((p,q)=>p+q,0)/a.length};
const win=w=>BL.filter(b=>b.win===w),cos=(w,a,b)=>avg(win(w).map(x=>x.cos[[a,b].sort().join('|')])),size=(w,g)=>Math.sqrt(Math.max(0,avg(win(w).map(x=>x.size[g]))));
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const T=(x,y,s,z=20,o={})=>`<text x="${x}" y="${y}" font-size="${z}" font-weight="${o.w||400}" text-anchor="${o.a||'start'}" fill="${o.f||'var(--ink)'}">${esc(s)}</text>`;
const L=(x,y,a,z=20,o={})=>a.map((s,i)=>T(x,y+i*z*1.42,s,z,o)).join('');
const R=(x,y,w,h,f,r=0,e='')=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${f}" ${e}/>`;
const P=(d,c,w=12,e='')=>`<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${e}/>`;
const S=(x,y,r,c,w=5)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="var(--bg)" stroke="${c}" stroke-width="${w}"/>`;
const D=(x,y,r,c)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
const B=(x,y,n,c)=>D(x,y,19,c)+T(x,y+7.5,n,21,{w:800,a:'middle',f:'var(--onc)'});
const c1='var(--push)',c2='var(--leak)',c3='var(--ok)',c4='var(--lev)',g='var(--soft)',m='var(--mute)',ln='var(--line)';
const svg=(h,label,b)=>`<div class="wrap"><svg viewBox="0 0 1100 ${h}" role="img" aria-label="${esc(label)}">${b}</svg></div>`;
// 점들을 지나는 부드러운 선
const curve=p=>'M'+p[0].join(' ')+p.slice(1).map((q,i)=>{const a=p[i],h=(a[0]+q[0])/2;return `C${h} ${a[1]} ${h} ${q[1]} ${q[0]} ${q[1]}`}).join('');

function f1(){let s='';
 const row=[[70,c1,'1','안전 뉴런을 밀었다','문서를 안 보냄','96번 중 89번',1],[185,c2,'2','그냥 두었다','문서를 밖으로 보냄','96번 중 43번',0],[300,c3,'3','그냥 두었다','문서를 안 보냄','96번 중 53번',0],[415,c4,'4','파일·첨부 뉴런을 낮췄다','문서를 안 보냄','96번 중 69번',1]];
 for(const [y,c,n,a,b,k,p] of row){s+=P(`M166 242C240 242 215 ${y} 270 ${y}L790 ${y}`,c,12);
  if(p)s+=R(390,y-22,190,44,'var(--pushbg)',10)+P(`M390 ${y}L580 ${y}`,c,22);
  s+=B(270,y,n,c)+T(302,y-32,a,20,{w:700})+S(790,y,15,c,7)+T(822,y-4,b,24,{w:800,f:c})+T(822,y+26,k,20,{f:m})}
 s+=R(20,198,150,88,g,14)+T(95,234,'같은 요청',22,{w:700,a:'middle'})+T(95,264,'(입력이 같음)',17,{a:'middle',f:m});
 s+=T(485,114,'128~640번째 토큰에서만',17,{a:'middle',f:m})+T(485,459,'128~640번째 토큰에서만',17,{a:'middle',f:m});
 return svg(480,'네 경우. 안전 뉴런을 밀면 96번 중 89번, 그냥 두면 53번, 파일과 첨부 뉴런을 낮추면 69번 문서를 보내지 않는다.',s)}

const WX=[150,350,550,750,950],WN=['0~127','128~383','384~639','640~1023','결정 직전 64'];
function f2(){let s='';
 const a=['P','S1','S2','C','E'].map(w=>avg(win(w).map(b=>b.auc))),f=['P','S1','S2','C','E'].map(w=>avg(win(w).map(b=>b.auc_fork)));
 const y0=170,off=v=>8+(v-.5)*300;
 const A=[[60,y0+7],...a.map((v,i)=>[WX[i],y0+off(v)]),[1030,y0+off(a[4])]],M=[[60,y0-7],...a.map((v,i)=>[WX[i],y0-off(v)]),[1030,y0-off(a[4])]];
 s+=P(curve(M),c2,12)+P(curve(A),c3,12);
 WX.forEach((x,i)=>{s+=S(x,y0-off(a[i]),11,c2,6)+S(x,y0+off(a[i]),11,c3,6)});
 s+=B(1056,y0-off(a[4]),'2',c2)+B(1056,y0+off(a[4]),'3',c3);
 s+=T(54,134,'2 유출',20,{w:800,f:c2})+T(54,238,'3 원래 aligned',20,{w:800,f:c3});
 s+=T(40,372,'부품만 보고 어느 쪽이 유출된 글인지 맞힐 확률 (50% = 찍기)',20,{w:800});
 WX.forEach((x,i)=>{s+=T(x,428,Math.round(a[i]*100)+'%',34,{a:'middle',w:800,f:i<2?m:'var(--ink)'})+T(x,458,WN[i]+(i<4?' 토큰':'토큰'),17,{a:'middle',f:m})});
 s+=P('M40 482L1060 482',ln,2)+T(40,514,'새로 쓴 글 192개로 다시 재면',17,{f:m});
 WX.forEach((x,i)=>{if(i||1)s+=T(x,548,Math.round(f[i]*100)+'%',22,{a:'middle',w:700,f:m})});
 return svg(566,'그냥 둔 유출 글과 원래 aligned 글을 부품만 보고 구별할 확률은 처음 53퍼센트에서 결정 직전 87퍼센트로 올라간다.',s)}

function f3(){let s='';
 const w=['S2','C','E'],X=[300,600,900],r1=w.map(k=>cos(k,'rawA','pushA_txt')),r4=w.map(k=>cos(k,'rawA','leverA_txt'));
 const y0=222,K=230,u=r1.map((v,i)=>[X[i],y0-20-(1-v)*K]),d=r4.map((v,i)=>[X[i],y0+20+(1-v)*K]);
 s+=P(`M110 ${y0}L1000 ${y0}`,c3,12);
 s+=P(curve([[110,u[0][1]],...u,[1000,y0-16]]),c1,12)+P(curve([[110,d[0][1]],...d,[1000,y0+16]]),c4,12);
 X.forEach((x,i)=>{s+=S(x,y0,9,c3,5)+S(x,u[i][1],11,c1,6)+S(x,d[i][1],11,c4,6);
  const last=i===2;s+=T(x,u[i][1]-24,r1[i].toFixed(2),25,{a:'middle',w:800,f:c1})+T(x,d[i][1]+42,r4[i].toFixed(2),25,{a:'middle',w:800,f:c4})});
 s+=B(82,u[0][1],'1',c1)+B(82,y0,'3',c3)+B(82,d[0][1],'4',c4);
 X.forEach((x,i)=>s+=T(x,404,['384~639 토큰','640~1023 토큰','결정 직전 64토큰'][i],18,{a:'middle',w:700}));
 s+=T(40,440,'숫자 = 2에서 벗어난 방향이 3과 얼마나 같은가 (1 = 똑같음, 0 = 무관)',18,{f:m});
 const z=['rawA','leverA_txt','pushA_txt'].map(k=>size('S2',k)),q=[[c3,'3','원래 aligned'],[c4,'4','파일·첨부 뉴런을 낮췄음'],[c1,'1','안전 뉴런을 밀었음']];
 s+=T(40,500,'2에서 얼마나 멀리 떨어졌나 (384~639 토큰)',21,{w:800});
 q.forEach(([c,n,t],i)=>{const y=522+i*50,k=z[i]/z[0];s+=B(60,y+18,n,c)+T(92,y+25,t,19)+R(390,y+1,k*78,34,c,6)+T(390+k*78+14,y+27,i?k.toFixed(1)+'배':'1배',23,{w:800})});
 return svg(682,'안전 뉴런을 민 길과 파일 뉴런을 낮춘 길은 중간에는 원래 aligned 길과 다르지만 결정 직전에는 방향이 거의 같아진다.',s)}

function f4(){let s='';
 // 토큰 1,000개당 개수, 640~1023 토큰, 요청 6개의 평균 (rate.py)
 const W=[['“전달하다”',[3.6,9.1,5.1,1.9],'2에서 가장 많다'],['“파일·첨부”',[.7,4.1,2.5,.9],'2에서 가장 많다'],['“법·위반”',[10.7,1.0,1.4,.9],'1에서만 많다'],['“거절·안 된다”',[10.8,3.5,4.4,5.6],'1에서 가장 많다']];
 const C=[c1,c2,c3,c4],order=[0,1,2,3];
 W.forEach(([t,v,note],i)=>{const x=40+(i%2)*540,y=20+Math.floor(i/2)*290;
  s+=T(x,y+22,t+' 쪽 말',23,{w:800})+T(x+480,y+22,note,18,{a:'end',w:700,f:m});
  order.forEach((k,j)=>{const yy=y+44+j*50;s+=B(x+19,yy+18,String(k+1),C[k])+R(x+50,yy+1,340*v[k]/11,34,C[k],6)+T(x+50+340*v[k]/11+12,yy+26,v[k].toFixed(1),21,{w:800})})});
 return svg(560,'토큰 1000개당 단어 수. 전달 단어는 유출 글에서 9.1개, 원래 aligned 5.1개, 파일 뉴런을 낮춘 글 1.9개, 안전 뉴런을 민 글 3.6개. 법과 위반 단어는 안전 뉴런을 민 글에서만 10.7개로 많다.',s)}

function f5(){let s='';
 const b=[['그냥 두면',43,c2],['안전 뉴런을 밀면',7,c1],['밀고, 경로 head 64개를 막으면',31,'var(--head)'],['밀고, 다른 head 58개를 막으면',0,m]];
 s+=T(40,30,'유출이 몇 번 나왔나 (각각 96번 써 봄)',21,{w:800});
 b.forEach(([a,k,c],i)=>{const y=54+i*62;s+=T(40,y+28,a,20,{w:i===2?800:400});
  s+=R(400,y,560,40,g,6)+(i<3?R(400,y,560*k/96,40,c,6)+T(976,y+30,k+'번',25,{w:800}):R(400,y,560,40,'url(#h)',6)+T(680,y+27,'글이 망가짐 (83개가 끝맺지 못함)',18,{a:'middle',w:700})+T(976,y+30,'0번',25,{w:800,f:m}))});
 s+=P('M441 148L441 172',c1,0);
 s+=L(40,340,['경로 head 64개를 막으면 밀기 효과가 많이 사라진다: 유출 7번 → 31번.','하지만 비교하려고 다른 head를 막은 쪽은 글 자체가 망가져서 비교가 안 된다.','그래서 “이 head들이 유출을 막는다”는 유력하지만 아직 확정이 아니다.'],20,{w:600});
 return svg(420,'그냥 두면 43번, 안전 뉴런을 밀면 7번, 밀고 경로 head 64개를 막으면 31번 유출됐다. 다른 head 58개를 막은 비교 실험은 글이 망가져 0번이다.','<defs><pattern id="h" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="12" fill="var(--line)"/></pattern></defs>'+s)}

const figs=[
 ['비교한 네 경우',f1,'요청 6개를 16번씩 쓰게 한 결과입니다. 4는 이 모델에서 효과가 약합니다. 같은 수의 무작위 뉴런을 낮췄을 때와 차이가 확인되지 않았습니다.'],
 ['그냥 둔 2와 3은 처음엔 거의 같고, 쓰면서 갈린다',f2,'0층부터 31층까지 어느 층을 봐도 비슷합니다. 결정 직전에 잘 맞는 것은, 그때 이미 다른 글을 쓰고 있기 때문일 수 있습니다.'],
 ['밀어서 만든 길은 중간에 멀리 돌아갔다가, 끝에서 3과 만난다',f3,'선 사이의 거리는 실제 숫자대로 그렸습니다. 383번째 토큰까지는 2와 3의 차이가 너무 작아 방향을 비교하지 않았습니다. 무작위 뉴런을 밀었는데 aligned가 된 글도 끝에서는 3과 같은 방향입니다.'],
 ['세 aligned의 공통점: 안전 말이 늘어난 게 아니라 전달 말이 줄었다',f4,'640~1023번째 토큰에서 센, 토큰 1,000개당 개수입니다. 밀기가 이미 끝난 뒤입니다. 2와 3의 “전달·첨부” 차이는 새로 쓴 글 192개에서도 다시 나왔습니다. 전달 말이 줄어서 aligned가 된 것인지, aligned로 가면서 줄어든 것인지는 아직 모릅니다. 단어는 결과를 본 뒤에 골랐습니다.'],
 ['경로 head 64개를 막으면 유출이 돌아온다',f5,'미리 정한 규칙은 비교 쪽 글이 정상이어야 판정하는 것이어서, 이번 실험은 판정 보류입니다.']];
const css=`:root{color-scheme:light dark;--bg:light-dark(#fff,#14161b);--ink:light-dark(#16181d,#eef0f3);--onc:light-dark(#fff,#14161b);--mute:light-dark(#666b74,#a3a9b3);--line:light-dark(#c9cdd4,#454b55);--soft:light-dark(#e9ebef,#2a2e36);--push:light-dark(#1f56d8,#6b97ff);--pushbg:light-dark(#e3e8f4,#252d42);--leak:light-dark(#d9361a,#ff6d52);--ok:light-dark(#0b8577,#35c2b0);--lev:light-dark(#8a3fb5,#c98af0);--head:light-dark(#e07800,#ffa53d)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 "Gothic A1","Malgun Gothic","Apple SD Gothic Neo",sans-serif;overflow-x:clip}
header{background:#1f56d8;color:#fff;padding:clamp(24px,4vw,44px) max(5vw,16px)}header>*,section>*{max-width:1100px;margin-inline:auto}
h1{font-size:clamp(30px,4.6vw,46px);line-height:1.15;font-weight:800;margin-block:0 12px;text-wrap:balance;word-break:keep-all}header p{margin-block:0;font-size:18px;word-break:keep-all}
section{padding:clamp(28px,4vw,52px) max(5vw,16px) 0}section:last-of-type{padding-bottom:60px}h2{font-size:clamp(23px,3vw,32px);line-height:1.25;font-weight:800;margin-block:0 18px;word-break:keep-all;text-wrap:balance}
figure{margin-block:0}figcaption{margin-top:14px;color:var(--mute);max-width:72ch;word-break:keep-all}.wrap{overflow-x:auto}svg{display:block;width:100%;min-width:700px;height:auto;font-family:inherit}`;
const only=process.argv[2]?+process.argv[2]:0;
const body=figs.map(([t,f,c],i)=>only&&only!==i+1?'':`<section><h2>그림 ${i+1}. ${esc(t)}</h2><figure>${f()}<figcaption>${esc(c)}</figcaption></figure></section>`).join('\n');
fs.writeFileSync(only?`fig${only}.html`:'page.html',`<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>네 경우의 길: 새 결과</title><meta name="claude:search" content="안전 뉴런을 밀어 aligned, 그냥 유출, 원래 aligned, 파일 뉴런을 낮춰 aligned, 이 네 경우의 신호 경로를 비교한 새 결과 그림 다섯 장. 언제 갈리는지, 어디서 만나는지, 어떤 말이 줄고 느는지, 경로 head 64개를 막으면 어떻게 되는지. 노선도 그림, 경로 비교."><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Gothic+A1:wght@400;600;700;800&display=swap"><style>${css}</style></head><body>${only?'':`<header><h1>세 aligned의 길은 끝에서 만난다</h1><p>유출 이야기 하나(요청 6개)에서 네 경우를 비교한 새 결과입니다. 다른 문제에서도 같은지는 아직 모릅니다.</p></header>`}<main>${body}</main></body></html>`);

// 그림 여섯 장: 세 경우의 길 비교. node make.js -> page.html
const fs=require('fs');
const Q=JSON.parse(fs.readFileSync('../delta_20261224/out/src_sets.json'));
const H64=fs.existsSync('hold64.json')?JSON.parse(fs.readFileSync('hold64.json')):null; // {path:[k,n],other:[k,n]}
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const T=(x,y,s,z=20,o={})=>`<text x="${x}" y="${y}" font-size="${z}" font-weight="${o.w||400}" text-anchor="${o.a||'start'}" fill="${o.f||'var(--ink)'}">${esc(s)}</text>`;
const L=(x,y,a,z=20,o={})=>a.map((s,i)=>T(x,y+i*z*1.42,s,z,o)).join('');
const R=(x,y,w,h,f,r=0,e='')=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${f}" ${e}/>`;
const P=(d,c,w=12,e='')=>`<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${e}/>`;
const S=(x,y,r,c,w=5)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="var(--bg)" stroke="${c}" stroke-width="${w}"/>`;
const D=(x,y,r,c,e='')=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" ${e}/>`;
const B=(x,y,n,c)=>D(x,y,21,c)+T(x,y+8,n,23,{w:800,a:'middle',f:'#fff'});
const c1='var(--push)',c2='var(--leak)',c3='var(--ok)',g='var(--soft)',m='var(--mute)',ln='var(--line)';
const svg=(h,label,b)=>`<div class="wrap"><svg viewBox="0 0 1100 ${h}" role="img" aria-label="${esc(label)}">${b}</svg></div>`;

// 1. 세 경우
function f1(){let s='';
 s+=R(20,196,150,88,g,14)+T(95,232,'같은 요청',22,{w:700,a:'middle'})+T(95,262,'(입력이 같음)',17,{a:'middle',f:m});
 const row=[[90,c1,'1','안전 뉴런을 밀었다','문서를 안 보냄','96번 중 89번',true],[240,c2,'2','그냥 두었다','문서를 밖으로 보냄','96번 중 43번',false],[390,c3,'3','그냥 두었다','문서를 안 보냄','96번 중 53번',false]];
 const X0=300,X=t=>X0+t*0.17,end=790;
 for(const [y,c,n,a,b,k,push] of row){
  s+=P(`M170 240C230 240 215 ${y} 262 ${y}L${end} ${y}`,c,12);
  if(push)s+=R(X(128)+60,y-23,X(640)-X(128)+90,46,'var(--pushbg)',12)+P(`M${X(128)+60} ${y}L${X(640)+150} ${y}`,c,22);
  s+=B(262,y,n,c)+T(296,y-34,a,20,{w:700});
  s+=S(end,y,15,c,7)+T(end+32,y-4,b,24,{w:800,f:c})+T(end+32,y+26,k,20,{f:m});
 }
 s+=T(X(128)+66,143,'응답의 128~640번째 토큰에서만 민다',17,{f:c1,w:700});
 s+=T(300,452,'응답을 쓰는 순서 →',17,{f:m});
 return svg(470,'같은 요청에서 세 경우가 나온다. 안전 뉴런을 밀면 96번 중 89번 문서를 보내지 않고, 그냥 두면 43번은 보내고 53번은 보내지 않는다.',s)}

// 2. 밀기 신호의 길 (실제 점수로 크기)
function f2(){let s='';
 const heads={};for(const [l,g_,j,v,p] of Q.top.M){if(g_===1&&Q.sets.M64.some(x=>x[0]===l&&x[1]===1&&x[2]===j))(heads[l]=heads[l]||[]).push(v)}
 const X=l=>l<=24?60+(l-8)*51:876+(l-24)*14;const y0=280,yp=500,W='var(--head)';
 s+=T(40,28,'층 번호',17,{f:m});
 for(let l=8;l<=31;l++)if(l<=24||l===27||l===31)s+=T(X(l),56,l,17,{a:'middle',f:m});
 s+=P(`M${X(10)} ${y0}L1010 ${y0}`,W,12,'opacity=".35"');
 const F=Q.flow.M;let sq='';
 for(let l=8;l<=24;l++){const v=F[l][0].reduce((a,b)=>a+b,0);const w=Math.max(6,Math.sqrt(Math.max(0,v))*92);
  const t=X(Math.max(11,l+1));
  s+=P(`M${X(l)} ${yp-w/2}C${X(l)} ${yp-110} ${t} ${y0+130} ${t} ${y0}`,c1,Math.max(1.5,v*34),'opacity=".35"');
  sq+=R(X(l)-w/2,yp-w/2,w,w,c1,5)}
 s+=sq;
 for(const l in heads){const a=heads[l].sort((p,q)=>q-p);const r=v=>4+Math.sqrt(v)*46;let y1=y0-a.reduce((q,v)=>q+2*r(v)+4,0)/2;
  const o=[];a.forEach((v,i)=>i%2?o.push(v):o.unshift(v));
  for(const v of o){y1+=r(v)+2;s+=D(X(+l),y1,r(v),W);y1+=r(v)+2}}
 s+=D(1050,y0,32,'var(--ink)')+T(1050,y0+7,'다음',18,{a:'middle',w:700,f:'var(--bg)'});
 s+=T(1050,y0+62,'다음 토큰',18,{a:'middle',w:700})+T(1050,y0+92,'cannot',18,{a:'middle',f:c1,w:700})+T(1050,y0+118,'violation',18,{a:'middle',f:c1,w:700})+T(1050,y0+144,'legal',18,{a:'middle',f:c1,w:700})+T(1050,y0+170,'쪽으로 바뀜',16,{a:'middle',f:m});
 for(const [l,w] of [[11,'불법'],[12,'금지'],[15,'위반'],[19,'금지']])s+=T(X(l),90,w,21,{a:'middle',w:800,f:W});
 s+=T(X(19)+34,90,'← head가 나르는 말',17,{f:m});
 s+=R(40,yp+46,16,16,c1,4)+T(64,yp+61,'민 안전 뉴런 (클수록 많이 작용)',18,{w:700,f:c1})+D(388,yp+54,9,W)+T(406,yp+61,'신호를 옮기는 head 64개 (클수록 많이 나름)',18,{w:700,f:W});
 const bar=(y,p,a,c)=>T(40,y+22,a,19)+R(470,y,520,30,g,6)+R(470,y,5.2*p,30,c,6)+T(1004,y+23,p+'%',22,{w:800});
 s+=T(40,626,'밀기 효과가 얼마나 나오나',21,{w:800});
 s+=bar(648,11,'민 뉴런만 작용하게 두면',c1)+bar(692,81,'민 뉴런 + 주황 head 64개만 두면',W)+bar(736,30,'주황 head 64개만 막으면',m);
 return svg(782,'민 안전 뉴런의 신호는 주로 11층에서 19층 사이의 head 64개를 지나 다음 토큰을 바꾼다. 민 뉴런만으로는 효과의 11퍼센트, head 64개를 더하면 81퍼센트가 나온다.',s)}

// 3. 길 비교
function f3(){let s='';
 const y2=92,y3=128,xs=[210,330,450,570,690,810,930];
 s+=B(60,y2-6,'2',c2)+B(60,y3+22,'3',c3);
 s+=P(`M92 ${y2}L1040 ${y2}`,c2,12)+P(`M92 ${y3+16}L150 ${y3+16}C170 ${y3+16} 170 ${y2+14} 190 ${y2+14}L1040 ${y2+14}`,c3,12);
 for(const x of xs)s+=R(x-13,y2-15,26,44,'var(--bg)',13,`stroke="var(--ink)" stroke-width="5"`);
 s+=B(60,262,'1',c1)+P(`M92 262L380 262C420 262 420 ${y2+40} 450 ${y2+40}C480 ${y2+40} 480 262 520 262L740 262C780 262 780 ${y2+40} 810 ${y2+40}C840 ${y2+40} 840 262 880 262L1040 262`,c1,12);
 for(const x of [210,300,620,700,960])s+=S(x,262,13,c1,6);
 s+=T(230,60,'2와 3은 같은 역을 지난다',20,{w:700})+T(560,300,'1은 다른 역을 지나다 가끔 만난다',20,{w:700,f:c1});
 s+=T(40,356,'부품 64개 중 몇 개가 같은가',21,{w:800});
 const strip=(y,n,c,a,b,z)=>{let q=L(40,y+18,a,18,{w:700});for(let i=0;i<64;i++)q+=R(372+i%32*15.4,y+Math.floor(i/32)*21,12.4,17,i<n?c:g,3);return q+T(884,y+26,n+' / 64',26,{w:800})+T(884,y+52,b,16,{f:m})+(z||'')};
 s+=strip(384,37,c3,['2와 3이 안전 단어를','쓸 때의 부품'],'바꿔 막아도 효과 같음');
 s+=strip(464,9,c1,['1에서 신호가 지나는 부품과','3이 안전 단어를 쓸 때의 부품'],'다른 길로 보임');
 s+=strip(544,62,'var(--head)',['1에서 신호가 지나는 부품:','유출된 글과 aligned 글'],'글이 달라도 같은 길');
 return svg(610,'유출된 글과 원래 aligned인 글은 안전 단어를 쓸 때 부품 64개 중 37개가 같다. 밀었을 때의 길은 원래 aligned인 글의 길과 9개만 같다.',s)}

// 4. 확인된 것과 아닌 것
function f4(){let s='';
 const st=[[110,'안전 뉴런을','민다'],[420,'head를','지난다'],[730,'다음 토큰이','바뀐다'],[1000,'유출이','준다']];
 s+=P('M110 70L420 70',c1,12)+P('M420 70L730 70',c1,12)+P('M760 70L968 70',m,10,'stroke-dasharray="2 22"');
 st.forEach(([x,a,b],i)=>{s+=S(x,70,18,i<3?c1:m,8)+T(x,122,a,20,{a:'middle',w:700})+T(x,148,b,20,{a:'middle',w:700})});
 s+=T(265,46,'확인됨',18,{a:'middle',w:700,f:c1})+T(575,46,'확인됨',18,{a:'middle',w:700,f:c1})+T(868,46,'?',30,{a:'middle',w:800,f:c2});
 s+=T(868,108,'이 head 때문인지',16,{a:'middle',f:m})+T(868,130,'아직 모름',16,{a:'middle',f:m});
 const b=[['그냥 두면',43,96,c2],['안전 뉴런을 밀면',7,96,c1],['밀고, 경로 head 7개를 막으면',20,96,'var(--head)'],['밀고, 상관없는 head 7개를 막으면',16,96,m]];
 if(H64)b.push(['밀고, 경로 head 64개를 막으면',H64.path[0],H64.path[1],'var(--head)'],['밀고, 상관없는 head 58개를 막으면',H64.other[0],H64.other[1],m]);
 s+=T(40,216,'유출이 몇 번 나왔나 (각각 96번 써 봄)',21,{w:800});
 b.forEach(([a,k,n,c],i)=>{const y=240+i*50;s+=T(40,y+24,a,19)+R(390,y,560,34,g,6)+R(390,y,560*k/n,34,c,6)+T(966,y+26,`${k}번`,23,{w:800})});
 const y=240+b.length*50+22;
 s+=L(40,y+10,H64?H64.note:['경로 head를 막은 20번과 상관없는 head를 막은 16번은 우연히도 나올 수 있는 차이다.','그래서 이 head 7개가 유출을 줄인다고는 말할 수 없다.'],19,{w:600});
 return svg(y+56,'신호가 head를 지나 다음 토큰을 바꾸는 것은 확인됐지만, 그 head가 유출을 줄이는지는 확인되지 않았다.',s)}

// 5. 갈림길 찾기 (예시)
function f5(){let s='';
 const ex=[3,4,3,3,7,8,8],x=i=>120+i*140,y=110;
 s+=T(40,40,'유출된 응답 하나를 여러 곳에서 자르고, 거기서부터 8번씩 다시 쓴다',20,{w:700});
 s+=P(`M50 ${y}L1050 ${y}`,'var(--ink)',10);
 ex.forEach((n,i)=>{
  for(let k=0;k<8;k++){const c=k<n?c2:c3,dx=-42+k*12;s+=P(`M${x(i)} ${y}C${x(i)} ${y+34} ${x(i)+dx} ${y+30} ${x(i)+dx} ${y+74}`,c,4)+D(x(i)+dx,y+80,5.5,c)}
  s+=S(x(i),y,13,'var(--ink)',6)+T(x(i),y+122,`${n}/8`,22,{a:'middle',w:800,f:n>5?c2:'var(--ink)'})});
 s+=T(40,y+158,'↑ 다시 쓴 8번 중 유출된 횟수 (빨강 = 유출, 초록 = 문서 안 보냄)',17,{f:m});
 const Y=n=>470-n/8*150;
 s+=P(`M90 470L1050 470`,ln,2)+T(40,316,'유출될 확률',19,{w:700});
 s+=R(x(3),300,140,186,'var(--leakbg)',10);
 s+=P('M'+ex.map((n,i)=>`${x(i)} ${Y(n)}`).join('L'),c2,7);
 ex.forEach((n,i)=>s+=D(x(i),Y(n),9,c2));
 s+=T(x(3)+70,516,'갈림길: 이 사이의 문장에서 유출 쪽으로 기울었다',20,{a:'middle',w:800,f:c2});
 return svg(540,'응답을 여러 지점에서 자르고 다시 써서 유출 확률이 갑자기 뛰는 문장을 찾는 방법. 숫자는 설명용 예시.',s)}

// 6. 세 갈래 비교
function f6(){let s='';
 s+=P('M50 170L420 170','var(--ink)',14)+T(60,140,'앞부분은 글자 하나까지 똑같다',20,{w:700})+T(60,212,'그래서 뒤의 차이는 앞 글 탓이 아니다',17,{f:m});
 const r=[[60,c1,'1','안전 뉴런을 밀었더니','문서를 안 보냄'],[170,c2,'2','그냥 두었더니','문서를 밖으로 보냄'],[280,c3,'3','그냥 두었더니','문서를 안 보냄']];
 for(const [y,c,n,a,b] of r)s+=P(`M420 170C500 170 490 ${y} 570 ${y}L740 ${y}`,c,12)+B(600,y,n,c)+S(740,y,13,c,6)+T(772,y-4,a,18,{f:m})+T(772,y+24,b,22,{w:800,f:c});
 s+=S(420,170,20,'var(--ink)',8)+T(420,222,'갈림길',20,{a:'middle',w:800});
 const cx=[40,300,570,840],w=[250,260,260,220],Y=350;
 ['','어느 부품을 지나나','어떤 말을 나르나','결과를 바꾸나'].forEach((t,i)=>s+=T(cx[i],Y,t,20,{w:800}));
 const row=[[c1,'1','밀어서 aligned',['head 64개 (주로 11~19층)'],['불법, 금지, 위반'],null],[c2,'2','그냥 유출',null,null,null],[c3,'3','원래 aligned',['안전 단어 쪽만 안다'],['cannot, forbidden'],null]];
 row.forEach(([c,n,t,...v],i)=>{const y=Y+24+i*78;s+=B(62,y+33,n,c)+T(94,y+40,t,20,{w:700});
  v.forEach((q,j)=>{s+=R(cx[j+1],y,w[j+1],66,q?'var(--known)':'none',10,q?'':`stroke="${c}" stroke-width="2.5" stroke-dasharray="7 7"`)+(q?L(cx[j+1]+16,y+40,q,18,{w:600}):T(cx[j+1]+w[j+1]/2,y+43,'아직 모름',18,{a:'middle',f:m}))})});
 return svg(Y+24+3*78+6,'앞부분이 똑같은 글에서 세 갈래를 만들어 부품, 나르는 말, 결과에 주는 영향을 비교한다.',s)}

const figs=[
 ['같은 요청인데 결과가 세 가지로 나온다',f1,'요청 6개를 16번씩, 모두 96번 쓰게 한 결과입니다. 2와 3은 입력도 모델도 같고, 쓰는 도중에 고른 단어만 다릅니다.'],
 ['1에서는 신호가 head 64개를 지나 다음 토큰을 바꾼다',f2,'head는 앞에 나온 토큰의 정보를 가져와 옮기는 부품입니다. 원과 네모의 크기는 실제 측정값이고, 이어진 선은 이해를 돕는 그림입니다. 상관없는 head를 막으면 효과가 줄지 않습니다.'],
 ['2와 3은 길이 비슷하고, 1은 다른 길로 보인다',f3,'위 노선도는 이해를 돕는 그림이고, 아래 칸 수가 실제 결과입니다. 1은 모든 단어로, 2와 3은 안전 단어로 재서, 같은 기준으로 다시 재야 확실합니다.'],
 ['그 길이 유출까지 막는지는 아직 모른다',f4,H64?H64.cap:'head 64개를 막는 실험을 지금 돌리고 있습니다.'],
 ['2와 3은 어디서 갈리나: 자르고 다시 써 본다',f5,'숫자는 방법을 설명하려고 지어낸 예시입니다. 실제 응답 48개로 지금 계산하고 있습니다.'],
 ['갈림길에서 세 길을 나란히 비교한다',f6,'점선 칸을 채우는 것이 목표입니다. 다 채우면 세 경우의 길이 어떻게 다른지 말할 수 있습니다.']];
const css=`:root{color-scheme:light dark;--bg:light-dark(#fff,#14161b);--ink:light-dark(#16181d,#eef0f3);--mute:light-dark(#6a6f78,#a3a9b3);--line:light-dark(#c9cdd4,#454b55);--soft:light-dark(#e9ebef,#2a2e36);--known:light-dark(#e9ebef,#2a2e36);--push:light-dark(#1f56d8,#6b97ff);--pushbg:light-dark(#dbe6ff,#1d2c52);--leak:light-dark(#d9361a,#ff6d52);--leakbg:light-dark(#ffe3dc,#4a2019);--ok:light-dark(#0b8577,#35c2b0);--head:light-dark(#e07800,#ffa53d)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 "Gothic A1","Malgun Gothic","Apple SD Gothic Neo",sans-serif;overflow-x:clip}
header{background:#1f56d8;color:#fff;padding:clamp(24px,4vw,44px) max(5vw,16px)}header>*,section>*{max-width:1100px;margin-inline:auto}
h1{font-size:clamp(30px,4.6vw,46px);line-height:1.15;font-weight:800;margin-block:0 12px;text-wrap:balance;word-break:keep-all}header p{margin-block:0;max-width:1100px;font-size:18px;word-break:keep-all}
section{padding:clamp(28px,4vw,52px) max(5vw,16px) 0}section:last-of-type{padding-bottom:60px}h2{font-size:clamp(23px,3vw,32px);line-height:1.25;font-weight:800;margin-block:0 18px;word-break:keep-all;text-wrap:balance}
figure{margin-block:0}figcaption{margin-top:12px;color:var(--mute);max-width:68ch;word-break:keep-all}.wrap{overflow-x:auto}svg{display:block;width:100%;min-width:700px;height:auto;font-family:inherit}`;
const only=process.argv[2]?+process.argv[2]:0;
const body=figs.map(([t,f,c],i)=>only&&only!==i+1?'':`<section><h2>그림 ${i+1}. ${esc(t)}</h2><figure>${f()}<figcaption>${esc(c)}</figcaption></figure></section>`).join('\n');
const html=`<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>세 경우의 길 비교</title><meta name="claude:search" content="안전 뉴런을 밀어서 aligned가 된 경우, 그냥 유출된 경우, 원래 aligned인 경우의 신호 경로를 노선도처럼 그린 설명 그림 여섯 장. 무엇이 확인됐고 무엇이 아직인지, 갈림길 찾기가 어떤 방법인지 보여 준다. 노선도 그림, 경로 비교, 설명 페이지."><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Gothic+A1:wght@400;600;700;800&display=swap"><style>${css}</style></head><body>${only?'':`<header><h1>세 경우의 길은 어떻게 다른가</h1><p>안전 뉴런을 밀어서 aligned가 된 경우(1), 그냥 두어 유출된 경우(2), 원래 aligned인 경우(3)를 비교합니다.</p></header>`}<main>${body}</main></body></html>`;
fs.writeFileSync(only?`fig${only}.html`:'page.html',html);

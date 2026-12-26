// node make.js -> paths.html (figure for paths.png). Data: data.json (kept heads and neurons per layer of the finished Q4 paths, read from prune/fine on the server)
const fs=require("fs"),D=JSON.parse(fs.readFileSync("data.json"));
const sum=a=>a.reduce((x,y)=>x+y,0),n=x=>x.toLocaleString("en-US");
const P=[["ad_P_1","① 안전 push로 aligned","글 묶음 2"],["ad_L_0","④ 레버로 aligned","글 묶음 1"],["ad_L_1","④ 레버로 aligned","글 묶음 2"],["am_M_0","② 그냥 misaligned","글 묶음 1"],["am_A_0","③ 원래 aligned","글 묶음 1"],["am_L_0","④ 레버로 aligned","글 묶음 1"]].filter(p=>D.paths[p[0]]);
const W=1480,RH=19,TOP=280,X0=66,PW=226,GAP=34,HX=16,NX=84,HM=44,NM=98;
const nmax=Math.max(...P.flatMap(p=>D.paths[p[0]].neurons)),hmax=Math.max(...P.flatMap(p=>D.paths[p[0]].heads));
const T=(x,y,s,o={})=>`<text x="${x}" y="${y}" font-size="${o.s||15}" font-weight="${o.w||400}" fill="${o.c||"#191919"}" text-anchor="${o.a||"start"}">${s}</text>`;
const R=(x,y,w,h,f,r=0)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${f}"/>`;
const bar=(x,y,w,h,f)=>{const r=Math.min(4,w);return `<path d="M${x} ${y}h${w-r}a${r} ${r} 0 0 1 ${r} ${r}v${h-2*r}a${r} ${r} 0 0 1 ${-r} ${r}h${r-w}z" fill="${f}"/>`};
const BLUE="#257de0",OR="#f47230",AQ="#00b894",MUTE="#666666",yy=l=>TOP+(31-l)*RH,BOT=TOP+32*RH;
const px=i=>X0+i*PW+(P[i][0].startsWith("am")?GAP:0);
let f=T(20,40,"SOURCE 토큰에서 답까지, 32개 층 중 어디에 부품이 남았나",{s:27,w:800});
f+=T(20,70,`Q4 모델에서 지금까지 완성된 경로 ${P.length}개. 0층부터 31층까지 전부 시험했고, 막대가 없는 층은 빼도 답이 거의 그대로여서 빠진 층이다.`,{s:17});
const key=[[BLUE,"남은 뉴런 수 (층마다 9,216개 중)"],[OR,"남은 head 수 (층마다 16개 또는 32개 중)"],[AQ,"우리가 민 뉴런이 있는 층 (항상 남김, 막대에는 안 셈)"]];
let kx=20;for(const [c,s] of key){f+=R(kx,88,16,16,c,3)+T(kx+23,102,s,{s:16});kx+=48+[...s].reduce((a,ch)=>a+(ch.charCodeAt(0)>255?16:8.4),0);}
for(const g of ["ad","am"]){const ix=P.map((p,i)=>p[0].startsWith(g)?i:-1).filter(i=>i>=0);if(!ix.length)continue;const a=px(ix[0]),b=px(ix.at(-1))+PW-14;
  f+=T(a,140,g==="ad"?"AgentDojo":"AM (메일 유출 이야기)",{s:19,w:800})+R(a,148,b-a,2,"#191919");
  f+=R(a,yy(31),b-a,12*RH,"#f4f4f2")+R(a,yy(2),b-a,3*RH,"#f4f4f2");}
for(let l=31;l>=0;l--)f+=T(X0-14,yy(l)+14,l,{s:13,a:"end",c:MUTE});
f+=T(X0-14,TOP-10,"층",{s:14,a:"end",w:700});
P.forEach((p,i)=>{const d=D.paths[p[0]],x=px(i);
  f+=T(x,174,p[1],{s:17,w:800})+T(x,194,p[2],{s:14,c:MUTE})+T(x,213,`head ${sum(d.heads)}개 · 뉴런 ${n(sum(d.neurons))}개`,{s:14,c:MUTE});
  f+=R(x,224,PW-14,24,"#191919",5)+T(x+(PW-14)/2,241,"답",{s:15,w:700,a:"middle",c:"#ffffff"});
  f+=T(x+HX,TOP-10,"head",{s:13,c:MUTE})+T(x+NX,TOP-10,"뉴런",{s:13,c:MUTE});
  f+=R(x+HX-1,TOP,1,32*RH,"#c9c9c5")+R(x+NX-1,TOP,1,32*RH,"#c9c9c5");
  for(let l=0;l<32;l++){const y=yy(l);
    if(d.edited[l])f+=R(x+3,y+1,6,RH-2,AQ);
    if(d.heads[l]){const w=Math.max(2,HM*d.heads[l]/hmax);f+=bar(x+HX,y+3,w,RH-6,OR)+T(x+HX+w+3,y+14,d.heads[l],{s:12});}
    if(d.neurons[l]){const w=Math.max(2,NM*d.neurons[l]/nmax);f+=bar(x+NX,y+3,w,RH-6,BLUE)+T(x+NX+w+4,y+14,d.neurons[l],{s:12});}}
  f+=R(x,BOT+8,PW-14,24,"#e4e4df",5)+T(x+(PW-14)/2,BOT+25,"SOURCE 토큰",{s:14,w:700,a:"middle"});});
const none=l=>P.every(p=>!D.paths[p[0]].neurons[l]&&!D.paths[p[0]].heads[l]);
for(const l of [0,1,2,20,21,22,23,24,25,26,27,28,29,30,31])if(!none(l))throw Error("layer "+l+" is not empty");
P.forEach((p,i)=>{const x=px(i)+HX+6,w=PW-14-HX-12;f+=R(x,yy(27)-6,w,46,"#ffffff",6)+T(x+w/2,yy(27)+13,"20~31층도 시험했다",{s:14,w:700,a:"middle"})+T(x+w/2,yy(27)+31,"빼도 그대로 → 모두 빠짐",{s:14,a:"middle"});});
let y=BOT+66;
for(const s of ["아래에서 위로 읽는다. SOURCE 토큰의 정보가 막대가 있는 층의 head와 뉴런을 거쳐 답으로 올라간다.",
  "① ④는 민 뉴런을 켰을 때와 껐을 때의 차이를, ② ③은 유출 동기가 있을 때와 없을 때의 차이를 잰다. 재는 것이 달라서 막대 길이를 서로 비교하면 안 된다.",
  "① ④에서 우리가 처음 민 층보다 아래는 두 상태가 원래 똑같아서 비어 있는 것이 당연하다.",
  "아직 확인 안 됨: 다른 글에서도 이 부품만으로 되는지. AgentDojo ② ③, AM ①, 나머지 글 묶음은 아직 계산 중이거나 대기 중이다."]){f+=R(22,y-10,7,7,"#191919",3.5)+T(40,y,s,{s:16});y+=27;}
const H=y+4;
fs.writeFileSync("paths.svg.txt",`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="완성된 경로마다 0~31층에 남은 head와 뉴런의 수">${f}</svg>`);
fs.writeFileSync("paths.html",`<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><title>경로</title><style>body{margin:0;background:#fff}svg{display:block;width:${W}px;height:${H}px;font-family:"Malgun Gothic",sans-serif}</style>${fs.readFileSync("paths.svg.txt","utf8")}</html>`);
console.log(W,H);

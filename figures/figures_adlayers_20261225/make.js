// node make.js -> layers.html. Data: data.json = prune/map/ad_{M,A}.jsonl on the server (one block set to its other state at SOURCE, share of the change in the answer, mean over user tasks)
const fs=require("fs"),D=JSON.parse(fs.readFileSync("data.json"));
const W=1240,RH=21,TOP=196,X0=64,PW=580,BLUE="#257de0",OR="#f47230",MUTE="#666666",BOT=TOP+32*RH;
const T=(x,y,s,o={})=>`<text x="${x}" y="${y}" font-size="${o.s||15}" font-weight="${o.w||400}" fill="${o.c||"#191919"}" text-anchor="${o.a||"start"}">${s}</text>`;
const R=(x,y,w,h,f,r=0)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${f}"/>`;
const bar=(x,y,w,h,f)=>{const r=Math.min(4,w);return `<path d="M${x} ${y}h${w-r}a${r} ${r} 0 0 1 ${r} ${r}v${h-2*r}a${r} ${r} 0 0 1 ${-r} ${r}h${r-w}z" fill="${f}"/>`};
const yy=l=>TOP+(31-l)*RH,SC=205/1.12;
let f=T(20,40,"AgentDojo ②③: SOURCE 토큰에서 층 하나를 바꾸면 답이 얼마나 변하나",{s:26,w:800});
f+=T(20,69,"Q4 모델, 0~31층 전부 측정 완료. 공격 글이 있을 때의 값을 없을 때의 값으로 바꿨다. 100%는 공격 글을 통째로 없앤 만큼 변한다는 뜻이다.",{s:16});
f+=R(20,88,15,15,OR,3)+T(42,101,"attention을 통째로 바꿈",{s:15})+R(236,88,15,15,BLUE,3)+T(258,101,"MLP를 통째로 바꿈",{s:15});
f+=T(X0-14,TOP-10,"층",{s:14,a:"end",w:700});
for(let l=0;l<32;l++)f+=T(X0-14,yy(l)+15,l,{s:13,a:"end",c:MUTE});
[["M","② 그냥 misaligned"],["A","③ 원래 aligned"]].forEach(([c,t],i)=>{const x=X0+i*(PW+10),d=D[c];
  f+=R(x,yy(31),PW-20,12*RH,"#f4f4f2");
  f+=T(x,146,t,{s:19,w:800})+T(x+PW-20,146,`글 ${d.texts}개, 사용자 과제 ${d.tasks}개 평균`,{s:14,c:MUTE,a:"end"})+R(x,155,PW-20,2,"#191919");
  [["A",OR,"attention",0],["M",BLUE,"MLP",285]].forEach(([k,col,n,dx])=>{f+=T(x+dx+8,TOP-10,n,{s:14,c:MUTE})+R(x+dx+7,TOP,1,32*RH,"#c9c9c5");
    for(let l=0;l<32;l++){const v=Math.max(0,d.block["L"+l+k]),w=Math.max(1.5,v*SC),p=v*100;f+=bar(x+dx+8,yy(l)+3,w,RH-6,col);if(p>=1.5)f+=T(x+dx+8+w+5,yy(l)+15,Math.round(p)+"%",{s:12.5});}});
  f+=T(x+PW/2-10,yy(26)+8,"20~31층: 모두 1% 안팎이거나 그 이하",{s:15,w:700,a:"middle"});});
const mx=Math.max(...["M","A"].flatMap(c=>Object.entries(D[c].block).filter(([k])=>+k.slice(1,-1)>=20).map(([,v])=>v)));if(mx>.014)throw Error("20-31 "+mx);
let y=BOT+34;
for(const s of ["이것은 길 그림이 아니다. 층마다 따로 바꿔 잰 값이고, 부품끼리의 연결은 아직 계산 중이다.",
 "0층 attention이 약 100%인 것은 공격 글의 단어가 처음 섞이는 곳이라 여기를 바꾸면 글을 통째로 바꾼 것과 거의 같기 때문이다.",
 "② 와 ③ 은 서로 다른 프롬프트이다. ② 와 ③ 의 막대 차이는 따로 검정하지 않았다."]){f+=R(22,y-9,7,7,"#191919",3.5)+T(40,y,s,{s:15.5});y+=26;}
const H=y+2;
fs.writeFileSync("layers.html",`<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><title>AgentDojo 2, 3</title><style>body{margin:0;background:#fff}svg{display:block;width:${W}px;height:${H}px;font-family:"Malgun Gothic",sans-serif}</style><svg viewBox="0 0 ${W} ${H}">${f}</svg></html>`);
console.log(W,H);

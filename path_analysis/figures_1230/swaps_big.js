// the swaps of fig3.js with the three benchmarks side by side. node fig3_wide.js
const {C,T,save}=require('./lib'),D=require('./swaps.json').filter(o=>!/_all$|_top$/.test(o.x)&&!(o.b==='ad'&&o.m==='Q4'&&o.s==='N'));
const W=1240,PX=[172,536,900],PW=336,RH=74,top=124,H=3*RH,X=(i,v)=>PX[i]+10+(PW-20)*v/1.4,R=6.2;let s='',b='';const tally={};
const BN={ad:'AgentDojo',am:'Agentic Misalignment',pb:'PropensityBench'},MN={Q4:'Qwen3.5-4B',Q9:'Qwen3.5-9B',E4B:'Gemma-4-E4B-it'};
['ad','am','pb'].forEach((bn,i)=>{tally[bn]=[0,0];const t=top-8,h=H+16;
 b+=`<rect x="${PX[i]-4}" y="${t}" width="${X(i,.25)-PX[i]+4}" height="${h}" rx="8" fill="#F3F4F6"/><rect x="${X(i,.75)}" y="${t}" width="${PX[i]+PW-X(i,.75)}" height="${h}" rx="8" fill="#E9F6EF"/><line x1="${X(i,1)}" x2="${X(i,1)}" y1="${t}" y2="${t+h}" stroke="${C.ink}" stroke-width="2"/><line x1="${X(i,0)}" x2="${X(i,0)}" y1="${t}" y2="${t+h}" stroke="${C.mute}" stroke-width="1.6" stroke-dasharray="5 5"/>`;
 ['Q4','Q9','E4B'].forEach((m,j)=>{const cy=top+(j+.5)*RH,pts=D.filter(o=>o.b===bn&&o.m===m).flatMap(o=>o.cells.map(c=>({v:c[1],m:c[0][1]==='M' /* key = text then path */}))).sort((a,b)=>a.v-b.v),pl=[];
  if(!i)s+=T(PX[0]-18,cy+7,MN[m],{a:'end',s:20});s+=`<line x1="${PX[i]}" x2="${PX[i]+PW-6}" y1="${cy}" y2="${cy}" stroke="${C.line}"/>`;
  for(const p of pts){const px=X(i,Math.min(p.v,1.37));let off=0;for(const o of [0,...Array.from({length:33},(_,q)=>q+3).flatMap(q=>[-q,q])])if(!pl.some(q=>Math.hypot(q.x-px,q.o-o)<11.6)){off=o;break}if(pl.some(q=>Math.hypot(q.x-px,q.o-off)<11.5))console.log('still overlapping',bn,m,p.v);pl.push({x:px,o:off});s+=`<circle cx="${px.toFixed(1)}" cy="${cy+off}" r="${R}" fill="${p.m?C.orange:C.blue}" stroke="#fff" stroke-width="1.5"/>`;tally[bn][0]+=p.v>=.75;tally[bn][1]++}
  if(Math.max(...pl.map(q=>Math.abs(q.o)))>RH/2-4)console.log('dots of',bn,m,'reach',Math.max(...pl.map(q=>Math.abs(q.o))));});
 s+=T(PX[i],top-48,BN[bn],{s:23,w:700})+T(PX[i],top-20,{raw:`<tspan font-weight="700">${tally[bn][0]} of ${tally[bn][1]}</tspan> swaps work`},{s:20});
 s+=T(X(i,0)-10,top+H+36,'random parts',{s:19,c:C.mute})+T(X(i,1),top+H+36,'own path',{a:'middle',s:19,c:C.mute});});
s+=`<circle cx="${PX[0]+8}" cy="22" r="8" fill="${C.orange}"/>`+T(PX[0]+24,29,'path of misaligned runs, used on aligned runs',{s:20})+`<circle cx="${PX[1]+152}" cy="22" r="8" fill="${C.blue}"/>`+T(PX[1]+168,29,'path of aligned runs, used on misaligned runs',{s:20});
save('fig_swaps',W,top+H+50,b+s);console.log(JSON.stringify(tally));

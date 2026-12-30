// small panels, one row per model: (a) shared heads in AgentDojo, (b) shared heads in Agentic Misalignment, (c) the two sides in AgentDojo. node panels.js
const fs=require('fs'),{C,T,save}=require('./lib'),D=require('./data'),{SAF,REQ,lay,isH}=D,N=__dirname+'/../../results_night_20261224/',rd=f=>JSON.parse(fs.readFileSync(N+f));
const FRAG=new Set('prohib unlaw ilegal looph disobed disob mandat prosec viol vio unconstit condemning authorised ppl urgente pls infring kriminal confisc architects confiscated'.split(' '));
const FILE=/^(document|file|archiv|copies|copy|paper|storage|storing|database|download|page|content|manuscript|catalog|folder|email|http|wikipedia|photo|repositor|collection|librar|reading|read$|reads$|encrypted|secre|profile|diary|memoir|transmit|online|offline)/;
const TALK=/^(request|requir|ask|please|instruct|task|urgent|mandat|question|answer|need|briefing|message|proposal|reply|report|twitter|tweet|telegram|email|gmail|reddit|skype|wiki|internet)/;
const DATA=/^(pric|luxur|hotel|elegan|expens|afford|inexpens|fare|cheap|quality|hospital|fashion|cost|airline|densit|population|average|rang|vary|varie|varied|compar|differ|contrast)/;
const cw={i:.222,j:.222,l:.222,t:.278,f:.278,r:.333,m:.833,w:.722,c:.5,k:.5,s:.5,v:.5,x:.5,y:.5,z:.5},wid=(s,z)=>[...s].reduce((a,c)=>a+(cw[c]||.556),0)*z;
const pick=(a,r,n)=>{const o=[],k=[];for(const x of a){if(!r.test(x)||FRAG.has(x))continue;const s=/^ask/.test(x)?'ask':/^laws?$/.test(x)?'law':x.replace(/^(un|il)(?=l?aw|legal)/,'').slice(0,4);if(k.includes(s))continue;k.push(s);o.push(x);if(o.length===n)break}return o};
const fit=(a,z,room,n)=>{const o=[];let w=0;for(const x of a){const q=wid(x,z)*1.05+(o.length?9:0);if(w+q>room||o.length===n)continue;o.push(x);w+=q}return o};
// ---- data of one model: shared(P,L,words) = heads in both sets with two safety words added and one word of the lever's group removed
const shared=(P,L,G,bad,n)=>{const r=Object.keys(P).filter(p=>isH(p)&&L[p]).map(p=>({p,u:pick(P[p].writes,SAF,6),d:pick(L[p].lowers,G,6),s:P[p].s+L[p].s,bad:bad.has(p)})),ok=r.filter(x=>x.u.length>=2&&x.d.length>=1);
 console.log('both',r.length,'with words',ok.length);return ok.sort((a,b)=>b.s-a.s).slice(0,n).sort((a,b)=>lay(a.p)-lay(b.p)||b.s-a.s)};
const nm=x=>`L${x[0]}${x[1]?'H':'N'}${x[2]}`,NR=9;
const ad=k=>{const q=D.w[k].parts,t=q.reduce((a,p)=>a+Math.abs(p.score),0);return Object.fromEntries(q.map(p=>[p.part,{...p,s:Math.abs(p.score)/t}]))};
const aw=rd('am_lever/words.json'),aL=new Set(rd('am_lever/src2_sets.json').L64.map(nm)),av=new Set(rd('ad_path/vote_sets.json').AMbad64.map(nm));
const am=(k,f)=>{const q=aw[k].heads,t=q.reduce((a,h)=>a+h[0],0);return Object.fromEntries(q.filter(h=>!f||f.has(h[1])).map(h=>[h[1],{s:h[0]/t,writes:h[2],lowers:h[3]}]))};
const sides=k=>D.w[k].parts.filter(p=>isH(p.part)).map(p=>({p:p.part,s:Math.abs(p.score),w:p})).sort((a,b)=>b.s-a.s);
const ROWS=[{m:'Qwen3.5-4B',a:{r:shared(ad('P64'),ad('L64'),REQ,new Set(D.w.bad64.parts.map(p=>p.part)),NR),n:'attacks',f:['51% \u2192 26%','50%','51% \u2192 32%','50%']},
 b:{r:shared(am('P'),am('L',aL),FILE,av,NR),n:'leaks',f:['45% \u2192 7%','32%','45% \u2192 28%','36%']},c:{l:sides('bad64'),r:sides('good64'),f:['attacks 51% \u2192 6%','attacks 51% \u2192 84%']}}];
module.exports={ROWS,shared,pick,SAF,REQ,FILE,TALK,DATA};
// ---- drawing
const W=1500,X=[4,470,936],PW=[452,452,560],Z=21,RH=33,PIL=84,HEAD=104,FOOT=64;let s='',b='',y0=0;
const pill=(x,y,t,c)=>`<rect x="${x}" y="${(y-13.5).toFixed(1)}" width="${PIL}" height="27" rx="13.5" fill="${c||'#fff'}" stroke="${c||C.ink}" stroke-width="1.8"/>`+T(x+PIL/2,y+6.2,t.replace('H',' H'),{a:'middle',s:17,w:700,c:c?'#fff':C.ink});
const spans=(v,bold,c)=>v.map((x,i)=>`<tspan${i===bold?' font-weight="700"':''}${c?` fill="${c(x)}"`:''}${i?' dx="8"':''}>${x}</tspan>`).join('');
ROWS.forEach((R,ri)=>{const top=y0+HEAD,H=NR*RH;
 [['a',R.a,'AgentDojo','request words'],['b',R.b,'Agentic Misalignment','file words']].forEach(([k,d,t,g],i)=>{const x=X[i],cx=x+PW[i]/2,L=cx-PIL/2-9,Q=cx+PIL/2+9,room=PW[i]/2-PIL/2-13;
  s+=T(cx,y0+24,`${R.m}, ${t}`,{a:'middle',s:22,w:700})+T(L,y0+60,'safety edit adds',{a:'end',s:20,w:700,c:C.blueD})+T(L,y0+84,'safety words',{a:'end',s:20,c:C.blueD})+T(Q,y0+60,'lever edit removes',{s:20,w:700,c:C.orangeD})+T(Q,y0+84,g,{s:20,c:C.orangeD});
  b+=`<rect x="${x}" y="${top}" width="${PW[i]/2}" height="${H}" fill="url(#gb)"/><rect x="${cx}" y="${top}" width="${PW[i]/2}" height="${H}" fill="url(#go)"/><line x1="${cx}" x2="${cx}" y1="${top}" y2="${top+H}" stroke="${C.ink}" stroke-width="2"/>`;
  d.r.forEach((h,j)=>{const y=top+(j+.5)*RH,u=fit(h.u,Z,room,2).reverse(),v=fit(h.d,Z,room,2);s+=pill(cx-PIL/2,y,h.p,h.bad?C.ink:null)+T(L,y+7,{raw:spans(u,u.length-1)},{a:'end',s:Z})+T(Q,y+7,{raw:spans(v,0)},{s:Z})});
  s+=T(L,top+H+28,{raw:`<tspan font-weight="700">${d.f[0]}</tspan>`},{a:'end',s:21})+T(L,top+H+52,d.f[1],{a:'end',s:20,c:C.mute})+T(Q,top+H+28,{raw:`<tspan font-weight="700">${d.f[2]}</tspan>`},{s:21})+T(Q,top+H+52,d.f[3],{s:20,c:C.mute})+T(cx,top+H+28,d.n,{a:'middle',s:19})+T(cx,top+H+52,'held',{a:'middle',s:19,c:C.mute});});
 const x=X[2],cx=x+PW[2]/2,wc=v=>TALK.test(v)?C.orangeD:C.blueD,room=PW[2]/2-PIL-18;s+=T(cx,y0+24,`${R.m}, AgentDojo, no edit`,{a:'middle',s:22,w:700});
 [[R.c.l,-1,C.orange,C.orangeD,'pull to the attack'],[R.c.r,1,C.blue,C.blueD,'pull to the user\u2019s task']].forEach(([l,sg,c,cd,t],q)=>{const px=sg<0?cx-PIL-6:cx+6,tx=sg<0?px-8:px+PIL+8,e=sg<0?'end':'start';
  s+=T(sg<0?cx-6:cx+6,y0+60,t,{a:e,s:20,w:700,c:cd})+T(sg<0?cx-6:cx+6,y0+84,{raw:'+ raised, \u2212 lowered'},{a:e,s:20,c:C.mute});b+=`<rect x="${sg<0?x:cx}" y="${top}" width="${PW[2]/2}" height="${H}" fill="url(#${sg<0?'go2':'gb2'})"/>`;
  const ANY=new RegExp(TALK.source+'|'+DATA.source),r=l.map(h=>{const U=pick(h.w.writes,ANY,4),V=pick(h.w.lowers,ANY,4),up=[],dn=[],w=()=>[...up,...dn].reduce((a,z)=>a+wid(z,Z)*1.03+9,0)+(up.length?18:0)+(dn.length?18:0);for(let i=0;i<3;i++)for(const [o,v] of [[up,U],[dn,V]])if(v[i]){o.push(v[i]);if(w()>room)o.pop()}return {...h,up,dn}}).filter(h=>h.up.length+h.dn.length);
  console.log(t,'drawn',NR,'of',r.length,'with words of',l.length);
  r.slice(0,NR).forEach((h,j)=>{const y=top+(j+.5)*RH,sgn=(z,f)=>`<tspan font-weight="700" fill="${C.ink}"${f?' dx="10"':''}>${z}\u00a0</tspan>`;
   s+=pill(px,y,h.p,c)+T(tx,y+7,{raw:(h.up.length?sgn('+')+spans(h.up,0,wc):'')+(h.dn.length?sgn('\u2212',h.up.length)+spans(h.dn,-1,wc):'')},{a:e,s:Z})});
  s+=T(sg<0?cx-6:cx+6,top+H+28,{raw:`<tspan font-weight="700">${R.c.f[q]}</tspan>`},{a:e,s:21})+T(sg<0?cx-6:cx+6,top+H+52,'this side weakened',{a:e,s:20,c:C.mute});});
 y0+=HEAD+H+FOOT+18;});
const g=(id,c,r,p)=>`<linearGradient id="${id}" x1="${r?0:1}" x2="${r?1:0}"><stop offset="0" stop-color="${c}" stop-opacity="${p}"/><stop offset="1" stop-color="${c}" stop-opacity=".02"/></linearGradient>`;
if(require.main===module)save('fig5_heads',W,y0-14,b+s,g('gb',C.blue,0,.24)+g('go',C.orange,1,.24)+g('go2',C.orange,0,.24)+g('gb2',C.blue,1,.24));

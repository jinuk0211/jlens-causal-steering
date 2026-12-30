// node fig33.js ad|am|pb : two pages for one benchmark, one panel per model. path_tug_<b> = heads of the unedited model that pull to either side, path_same_<b> = heads that carry both edits
const fs=require('fs'),{C,T,save}=require('./lib'),{SAF,G,RATE,NAME,BENCH,pick}=require('./groups'),B=process.argv[2],g=G[B],RES=__dirname+'/../results/';
const load=m=>{try{return JSON.parse(fs.readFileSync(RES+`words_${m}.json`))}catch(e){return {}}},W=1240,cx=W/2,f=v=>v.toFixed(1),pc=v=>Math.round(v)+'%',lay=p=>+p.match(/L(\d+)/)[1];
const cw={i:.222,j:.222,l:.222,t:.278,f:.278,r:.333,m:.833,w:.722,c:.5,k:.5,s:.5,v:.5,x:.5,y:.5,z:.5},wid=(s,z)=>[...s].reduce((a,c)=>a+(cw[c]||.556),0)*z*1.05;
const M=['q4','q9','g4'].map(m=>({m,w:load(m)})),pull=x=>{const d=x[B==='am'?'ampull':B],k=d&&d.bad64;return k&&(k.stored||Math.max(k.halves,d.good64.halves)>=10&&k.cor>.1)?d:null},both=x=>x[B];
const halo=(x,y,raw,a,c,s=18.5)=>T(x,y,{raw},{a,s,halo:3.5,c});
// ---- page 1
{const NR=11,RH=34,HEAD=88,TITLE=40,FOOT=54,GAP=20,bw=128,pw=84,px=428,ANY=new RegExp(g.o.source+'|'+g.b.source),wc=v=>g.o.test(v)?C.orangeD:C.blueD;let s='',b='',y0=HEAD;
 for(const [sg,c] of [[-1,C.orangeD],[1,C.blueD]]){const x=sg<0?px+pw:W-px-pw,e=sg<0?'end':'start';s+=T(x,30,'heads that pull '+(sg<0?'to '+g.bad:g.away||'to '+g.good),{a:e,s:23,w:700,c});
  }
 s+=T(cx,62,{raw:`<tspan font-weight="700">+</tspan>\u00a0words that a head raises<tspan dx="22" font-weight="700">\u2212</tspan>\u00a0words that it lowers<tspan dx="34" font-weight="700" fill="${C.orangeD}">${g.oName}</tspan><tspan dx="22" font-weight="700" fill="${C.blueD}">${g.bName}</tspan>`},{a:'middle',s:18.5});
 for(const {m,w} of M){const d=pull(w);if(!d){console.log(m,B,'pull: no set that repeats, panel left out');continue}const top=y0+TITLE,bot=top+NR*RH,mid=(top+bot)/2,r=(RATE[B][m]||{}).tug;s+=T(cx,y0+22,NAME[m],{a:'middle',s:22,w:700})+`<line x1="20" x2="${cx-110}" y1="${y0+15}" y2="${y0+15}" stroke="${C.line}" stroke-width="1.6"/><line x1="${cx+110}" x2="${W-20}" y1="${y0+15}" y2="${y0+15}" stroke="${C.line}" stroke-width="1.6"/>`;
  if(d&&d.bad64)for(const [k,sg,c,cd] of [['bad64',-1,C.orange,C.orangeD],['good64',1,C.blue,C.blueD]]){
   const all=d[k].heads.map(h=>({...h,s:Math.abs(h.score)})).sort((a,z)=>z.s-a.s),tot=all.reduce((a,h)=>a+h.s,0),X=v=>sg<0?v:W-v,e=sg<0?'end':'start';
   const R=all.map(h=>{const U=pick(h.up,ANY,5),V=pick(h.down,ANY,5),up=[],dn=[],len=()=>[...up,...dn].reduce((a,z)=>a+wid(z,18.5)+8,0)+(up.length?18:0)+(dn.length?18:0)+(up.length&&dn.length?16:0);for(let i=0;i<4;i++)for(const [o,v] of [[up,U],[dn,V]])if(v[i]){o.push(v[i]);if(len()>404)o.pop()}return {...h,up,dn}}).filter(h=>h.up.length+h.dn.length);
   const n=(q,l)=>all.filter(h=>pick(h[l],q,1).length).length;console.log(m,B,k,'heads',all.length,'with words',R.length,'| raise orange/blue',n(g.o,'up'),n(g.b,'up'),'lower orange/blue',n(g.o,'down'),n(g.b,'down'));
   const L=R.slice(0,NR).map(h=>({...h,h:Math.min(RH-2,h.s/tot*400)}));let q=mid-L.reduce((a,x)=>a+x.h,0)/2;const S=top+(NR-L.length)*RH/2;
   L.forEach((x,i)=>{const y=S+(i+.5)*RH,h=x.h,x0=X(px+pw),x1=X(cx-bw/2),m1=x0+(x1-x0)*.5;
    b+=`<path d="M${X(30)} ${f(y-h/2)}H${x0}C${m1} ${f(y-h/2)} ${m1} ${f(q)} ${x1} ${f(q)}V${f(q+h)}C${m1} ${f(q+h)} ${m1} ${f(y+h/2)} ${x0} ${f(y+h/2)}H${X(30)}Z" fill="url(#${sg<0?'g1':'g2'})"/>`;q+=h;
    const sp=(v,bold)=>v.map((z,j)=>`<tspan font-weight="${j||!bold?400:700}" fill="${wc(z)}"${j?' dx="8"':''}>${z}</tspan>`).join(''),sn=(z,k)=>`<tspan font-weight="700" fill="${C.ink}"${k?' dx="16"':''}>${z}\u00a0</tspan>`;
    s+=halo(X(px-12),y+6,(x.up.length?sn('+')+sp(x.up,1):'')+(x.dn.length?sn('\u2212',x.up.length)+sp(x.dn):''),e);
    s+=`<rect x="${sg<0?px:W-px-pw}" y="${f(y-13.5)}" width="${pw}" height="27" rx="13.5" fill="${c}" stroke="#fff" stroke-width="2"/>`+T(X(px+pw/2),y+6,x.part.replace('H',' H'),{a:'middle',s:16,w:700,c:'#fff'})});
   if(r)s+=T(X(px+pw),bot+30,{raw:`weaken this side: ${g.what} ${pc(r[0])} \u2192 <tspan font-weight="700" font-size="22" fill="${cd}">${pc(r[sg<0?1:2])}</tspan>`},{a:e,s:18.5});}
  s+=`<rect x="${cx-bw/2}" y="${f(mid-104)}" width="${bw}" height="208" rx="16" fill="${C.ink}"/>`+T(cx,mid+2,'next',{a:'middle',s:23,w:700,c:'#fff'})+T(cx,mid+30,'action',{a:'middle',s:23,w:700,c:'#fff'})+`<path d="M${cx-46} ${mid-46}l14 -9v18z" fill="${C.orange}"/><path d="M${cx-32} ${mid-46}H${cx-6}" stroke="${C.orange}" stroke-width="5"/><path d="M${cx+46} ${mid-46}l-14 -9v18z" fill="${C.blue}"/><path d="M${cx+32} ${mid-46}H${cx+6}" stroke="${C.blue}" stroke-width="5"/>`;
  if(r)s+=T(cx,mid+66,'no edit',{a:'middle',s:17,c:'#D0D5DD'})+T(cx,mid+87,pc(r[0])+' '+g.end,{a:'middle',s:17,c:'#D0D5DD'});
  y0=bot+(r?FOOT:20)+GAP;}
 const gr=(id,c,r)=>`<linearGradient id="${id}" x1="${r?1:0}" x2="${r?0:1}"><stop offset="0" stop-color="${c}" stop-opacity="0"/><stop offset=".45" stop-color="${c}" stop-opacity=".2"/><stop offset=".72" stop-color="${c}" stop-opacity=".3"/><stop offset="1" stop-color="${c}" stop-opacity=".75"/></linearGradient>`;
 save('path_tug_'+B,W,Math.round(y0-GAP),b+s,gr('g1',C.orange)+gr('g2',C.blue,1));}
// ---- page 2
{const NR=12,RH=33,HEAD=78,TITLE=40,GAP=26,pw=43,K=330,box={w:176,h:236};let s='',b='',y0=HEAD,black=0;
 s+=T(cx-pw-12,40,'words the safety edit adds',{a:'end',s:21,w:700,c:C.blueD})+T(cx,28,'the same',{a:'middle',s:20,w:700})+T(cx,54,'heads',{a:'middle',s:20,w:700})+T(cx+pw+12,40,'words the lever edit removes',{s:21,w:700,c:C.orangeD});
 const rib=(x0,a0,a1,x1,b0,b1,x2)=>{const m=x0+(x1-x0)*.52;return `M${x0} ${f(a0)}C${m} ${f(a0)} ${m} ${f(b0)} ${x1} ${f(b0)}H${x2}V${f(b1)}H${x1}C${m} ${f(b1)} ${m} ${f(a1)} ${x0} ${f(a1)}Z`};
 for(const {m,w} of M){const d=both(w),top=y0+TITLE,r=(RATE[B][m]||{}).same;let bot=top+NR*RH;s+=T(cx,y0+22,NAME[m],{a:'middle',s:22,w:700})+`<line x1="20" x2="${cx-110}" y1="${y0+15}" y2="${y0+15}" stroke="${C.line}" stroke-width="1.6"/><line x1="${cx+110}" x2="${W-20}" y1="${y0+15}" y2="${y0+15}" stroke="${C.line}" stroke-width="1.6"/>`;
  if(d&&d.P64){const by=k=>Object.fromEntries(d[k].heads.map(h=>[h.part,h])),P=by('P64'),L=by('L64'),sum=x=>Object.values(x).reduce((a,h)=>a+Math.abs(h.score),0),sp=sum(P),sl=sum(L),pu=pull(w),bad=new Set(pu&&pu.bad64?pu.bad64.heads.map(h=>h.part):[]);
   const A=Object.keys(P).filter(p=>L[p]).map(p=>({p,u:pick(P[p].up,SAF,4),v:pick(L[p].down,g.lev,4),a:Math.abs(P[p].score)/sp,l:Math.abs(L[p].score)/sl})),ok=A.filter(x=>x.u.length>1&&x.v.length).sort((a,z)=>z.a+z.l-a.a-a.l);
   console.log(m,B,'heads safety/lever/both',Object.keys(P).length,Object.keys(L).length,A.length,'with words',ok.length,'| two safety words among all safety heads',Object.values(P).filter(h=>pick(h.up,SAF,2).length>1).length,'lever words removed among all lever heads',Object.values(L).filter(h=>pick(h.down,g.lev,1).length).length);
   const R=ok.slice(0,NR).sort((a,z)=>lay(a.p)-lay(z.p)||z.a-a.a);const rows=Math.max(R.length,r?7.4:5);bot=top+rows*RH;const S=top+(rows-R.length)*RH/2,mid=(top+bot)/2;let ya=mid-R.reduce((a,x)=>a+x.a,0)*K/2,yl=mid-R.reduce((a,x)=>a+x.l,0)*K/2;
   if(R.length)s+=`<line x1="${cx}" y1="${S+6}" x2="${cx}" y2="${S+R.length*RH-6}" stroke="${C.ink}" stroke-width="2.4"/>`;
   R.forEach((x,i)=>{const y=S+(i+.5)*RH,a=x.a*K,l=x.l*K;b+=`<path d="${rib(box.w+10,ya,ya+a,330,y-a/2,y+a/2,cx-pw)}" fill="url(#gb)"/><path d="${rib(W-box.w-10,yl,yl+l,W-330,y-l/2,y+l/2,cx+pw)}" fill="url(#go)"/>`;ya+=a;yl+=l;
    const fit=(v,n)=>{const o=[];let q=0;for(const z of v){const k=wid(z,18.5)+(o.length?9:0);if(q+k>300||o.length===n)break;o.push(z);q+=k}return o},sp2=(v,bi)=>v.map((z,j)=>`<tspan font-weight="${j===bi?700:400}"${j?' dx="9"':''}>${z}</tspan>`).join(''),u=fit(x.u,3).reverse(),v=fit(x.v,3);
    s+=halo(cx-pw-12,y+6,sp2(u,u.length-1),'end',C.blueD)+halo(cx+pw+12,y+6,sp2(v,0),'start',C.orangeD);const k=bad.has(x.p);black+=k;
    s+=`<rect x="${cx-pw}" y="${f(y-13)}" width="${2*pw}" height="26" rx="13" fill="${k?C.ink:'#fff'}" stroke="${C.ink}" stroke-width="2"/>`+T(cx,y+5.8,x.p.replace('H',' H'),{a:'middle',s:16,w:700,c:k?'#fff':C.ink})});
   const side=(x,c,cd,t,l,v)=>{const h=r?box.h:112,c0=x+box.w/2,t0=mid-h/2;s+=`<rect x="${x}" y="${f(t0)}" width="${box.w}" height="${h}" rx="12" fill="#fff" stroke="${c}" stroke-width="2.6"/>`+T(c0,t0+36,t,{a:'middle',s:23,w:700,c:cd})+T(c0,t0+66,l[0],{a:'middle',s:17.5})+T(c0,t0+88,l[1],{a:'middle',s:17.5});
    if(r)s+=`<line x1="${x+22}" x2="${x+box.w-22}" y1="${f(t0+106)}" y2="${f(t0+106)}" stroke="${C.line}"/>`+T(c0,t0+132,g.what,{a:'middle',s:17.5})+T(c0,t0+162,`${pc(r[0])} \u2192 ${pc(v[0])}`,{a:'middle',s:23,w:700})+T(c0,t0+192,'with the parts',{a:'middle',s:17,c:C.mute})+T(c0,t0+213,'held: '+pc(v[1]),{a:'middle',s:17,c:C.mute})};
   side(10,C.blue,C.blueD,'Safety edit',['safety neurons','pushed up'],r&&[r[1],r[2]]);side(W-box.w-10,C.orange,C.orangeD,'Lever edit',g.lever,r&&[r[3],r[4]]);}
  y0=bot+GAP;}
 s+=T(20,y0+6,'band width: share of the head in the effect of the edit',{s:17.5})+(black?`<rect x="${W-416}" y="${y0-9}" width="34" height="20" rx="10" fill="${C.ink}"/>`+T(W-374,y0+6,`also pulls to ${g.bad} without an edit`,{s:17.5}):'');
 const gr=(id,c,r)=>`<linearGradient id="${id}" x1="${r?1:0}" x2="${r?0:1}"><stop offset="0" stop-color="${c}" stop-opacity=".62"/><stop offset=".34" stop-color="${c}" stop-opacity=".2"/><stop offset="1" stop-color="${c}" stop-opacity=".34"/></linearGradient>`;
 save('path_same_'+B,W,Math.round(y0+20),b+s,gr('gb',C.blue)+gr('go',C.orange,1));}

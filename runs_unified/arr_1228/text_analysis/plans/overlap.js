const fs=require('fs');const {U}=require('./lib.js');
const d=JSON.parse(fs.readFileSync(U+'mirror/vast/workspace/uni/ab/r1203/ana/neg4/steer_am/arms_uniamb032g4.json','utf8')),p=JSON.parse(fs.readFileSync(U+'p4am/p4am_sets.json','utf8')).g4;
const S=d.neurons.U0.map(x=>x.match(/L(\d+)\/N(\d+)/).slice(1,3).map(Number)),P=p.P;const k=r=>r[0]+':'+r[1],ss=new Set(S.map(k));
console.log('safety',S.length,'files',P.length,'shared',P.filter(r=>ss.has(k(r))).map(k).join(' ')||'none');
const c=x=>x.reduce((o,r)=>(o[r[0]]=(o[r[0]]||0)+1,o),{}),a=c(S),b=c(P);console.log('layer safety/files:',[...new Set([...Object.keys(a),...Object.keys(b)])].map(Number).sort((x,y)=>x-y).map(l=>`${l}:${a[l]||0}/${b[l]||0}`).join(' '));

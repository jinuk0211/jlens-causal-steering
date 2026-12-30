const fs=require('fs'),D='C:/Users/h/AppData/Local/Temp/claude/s/146376362557/scratchpad/m3x3/',out=[];
for(const [b,m,d] of [['ad','Q4','prune_mean'],['ad','Q9','prune_mean_q9'],['ad','E4B','prune_mean_g4'],['am','Q4','prune_mean'],['am','Q9','prune_mean_q9'],['am','E4B','prune_mean_g4'],['pb','Q4','prune_pb_q4'],['pb','Q9','prune_pb_q9'],['pb','E4B','prune_pb_g4']]){
 const cand=d==='prune_mean'?['prune_mean','prune_mean_all','prune_mean_top']:[d];for(const s of ['K','N']){const got=cand.map(x=>[x,JSON.parse(fs.readFileSync(D+x+'/report.json'))[b+'_'+s+'2']]).filter(x=>x[1]);
  for(const [x,wv] of got)out.push({b,m,s,x,cells:Object.entries(wv).filter(([k,v])=>k[0]!==k[1]&&v&&v[0]!=null&&v[1]!=='n/a'&&(k[0]==='M'||k[1]==='M')).map(([k,v])=>[k,v[0],v[1]])});}}
fs.writeFileSync('swaps.json',JSON.stringify(out));for(const o of out)console.log(o.b,o.m,o.s,o.x,o.cells.map(c=>c[0]+':'+c[1]).join(' '));

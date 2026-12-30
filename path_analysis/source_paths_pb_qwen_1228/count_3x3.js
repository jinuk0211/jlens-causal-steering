// counts passes and swap cells of all nine cells from the stored report.json files (nothing new is judged). node count_3x3.js FOLDER
const fs=require('fs'),D=process.argv[2]+'/',J=d=>JSON.parse(fs.readFileSync(D+d+'/report.json'));
const sum={},rows=[];
for(const [b,m,ds] of [['ad','Q4',['prune_mean','prune_mean_all','prune_mean_top']],['ad','Q9',['prune_mean_q9']],['ad','E4B',['prune_mean_g4']],['am','Q4',['prune_mean','prune_mean_all','prune_mean_top']],['am','Q9',['prune_mean_q9']],['am','E4B',['prune_mean_g4']],['pb','Q4',['prune_pb_q4']],['pb','Q9',['prune_pb_q9']],['pb','E4B',['prune_pb_g4']]])
 for(const d of ds){const r=J(d);for(const [s,n] of [['K','layers+heads'],['N','neurons']]){const a=r[b+'_'+s+'1'],w=r[b+'_'+s+'2'];if(!a){console.log(b,m,d,n,'no entry');continue;}
  const cells=Object.entries(w||{}).filter(([k,v])=>k[0]!==k[1]&&v&&v[0]!=null&&v[1]!=='n/a');const c={};cells.forEach(([k,v])=>c[v[1]]=(c[v[1]]||0)+1);
  console.log(b,m,d,n,'pass',JSON.stringify(a),'swap',cells.length,JSON.stringify(c),'| not same:',cells.filter(([k,v])=>v[1]!=='same').map(([k,v])=>k+' '+v[0]).join(', '),'| M texts:',cells.filter(([k])=>k[0]==='M').map(([k,v])=>k+' '+v[0]+' '+v[1]).join(', '));}}

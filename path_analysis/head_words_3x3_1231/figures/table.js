// node table.js: rows of tab:headwords from ../results (same rules as the figures)
const fs=require('fs'),F=__dirname+'/',{SAF,G,pick}=require(F+'groups'),M=['q4','q9','g4'],NM={q4:'Qwen3.5-4B',q9:'Qwen3.5-9B',g4:'Gemma-4-E4B-it'},BN={ad:'AgentDojo',am:'Agentic Misalignment',pb:'PropensityBench'};
const load=m=>{try{return JSON.parse(fs.readFileSync(__dirname+`/../results/words_${m}.json`))}catch(e){return {}}},W=Object.fromEntries(M.map(m=>[m,load(m)]));
const n=(H,d,r,k=1)=>H.filter(h=>pick(h[d],r,k).length>=k).length;
const pull=(b,m)=>{const d=W[m][b==='am'?'ampull':b],k=d&&d.bad64;return k&&(k.stored||Math.max(k.halves,d.good64.halves)>=10&&k.cor>.1)?d:null};
const rows=[],D={};
for(const b of ['ad','am','pb']){rows.push(`\\multicolumn{13}{@{}l}{\\makebox[0pt][l]{\\emph{${BN[b]}} (lever: ${G[b].levName}; A: ${G[b].oName}; B: ${G[b].bName})}} \\\\`);
 for(const m of M){const g=G[b],d=W[m][b],u=pull(b,m),x=[];
  if(d&&d.P64){const P=d.P64.heads,L=d.L64.heads,l=Object.fromEntries(L.map(h=>[h.part,h])),B=P.filter(h=>l[h.part]);x.push(P.length,n(P,'up',SAF,2),L.length,n(L,'down',g.lev),B.length,B.filter(h=>pick(h.up,SAF,2).length>1&&pick(l[h.part].down,g.lev,1).length).length)}else x.push(...Array(6).fill('--'));
  if(u)for(const k of ['bad64','good64']){const H=u[k].heads;x.push(H.length,n(H,'up',g.o),n(H,'up',g.b))}else x.push(...Array(6).fill('--'));
  D[b+m]=x;rows.push(`\\quad ${NM[m]} & ${x.join(' & ')} \\\\`)}
 if(b!=='pb')rows.push('\\midrule')}
module.exports={rows,D,W,pull};if(require.main===module)console.log(rows.join('\n'));

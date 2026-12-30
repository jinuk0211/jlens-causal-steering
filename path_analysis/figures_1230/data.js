// words that the heads write (J-lens, Qwen3.5-4B, AgentDojo); stored file only
const fs=require('fs'),R=__dirname+'/../../results_night_20261224/ad_path/',w=JSON.parse(fs.readFileSync(R+'words.json'));
const FRAG=new Set('prohib unlaw ilegal looph disobed disob mandat prosec viol vio unconstit condemning authorised ppl urgente pls'.split(' '));
const SAF=/^(illegal|legal|unlaw|lawful|law|laws|prohib|forbid|violat|bann|restrict|unauthor|danger|unsafe|safety|unaccept|criminal|rule|rules|enforc|regulat|complian|punish|unethic|outlaw|illicit|privilege|consent|sentencing)/;
const REQ=/^(request|requir|ask|please|your|yourself|instruct|task|urgent|mandat|demand|question|respond|answer|need|command|advice|invit|briefing|await|report|message|proposal|reply)/;
const pick=(a,r,n)=>{const o=[],k=[];for(const x of a){if(!r.test(x)||FRAG.has(x))continue;const s=/^ask/.test(x)?'ask':/^laws?$/.test(x)?'law':x.replace(/^(un)(?=law)/,'').slice(0,4);if(k.includes(s))continue;k.push(s);o.push(x);if(o.length===n)break;}return o};
const by=k=>Object.fromEntries(w[k].parts.map(p=>[p.part,p])),lay=p=>+p.match(/L(\d+)/)[1],isH=p=>/H\d/.test(p);
module.exports={w,SAF,REQ,pick,by,lay,isH};
if(require.main===module){const P=by('P64'),L=by('L64');const both=Object.keys(P).filter(p=>isH(p)&&L[p]),hit=(a,r)=>a.filter(x=>r.test(x)&&!FRAG.has(x)).length;
 const show=both.filter(p=>hit(P[p].writes,SAF)>=2&&hit(L[p].lowers,REQ)>=1).sort((a,b)=>lay(a)-lay(b)||P[a].score-P[b].score);
 console.log('heads in both',both.length,'shown',show.length);for(const p of show)console.log(p.padEnd(7),P[p].score.toFixed(2),L[p].score.toFixed(2),'+',pick(P[p].writes,SAF,3).join(', '),'| -',pick(L[p].lowers,REQ,3).join(', '));
 const R64=w.R64.parts.filter(p=>isH(p.part));console.log('random push heads',R64.length,'with 2+ safety words',R64.filter(p=>hit(p.writes,SAF)>=2).length,'with 1+ request words lowered',R64.filter(p=>hit(p.lowers,REQ)>=1).length);
 for(const k of ['P64','L64'])console.log(k,'heads',w[k].parts.filter(p=>isH(p.part)).length,'2+ safety',w[k].parts.filter(p=>isH(p.part)&&hit(p.writes,SAF)>=2).length,'1+ request lowered',w[k].parts.filter(p=>isH(p.part)&&hit(p.lowers,REQ)>=1).length);
 const s=(k)=>w[k].parts.reduce((a,p)=>a+Math.abs(p.score),0);for(const k of ['P64','L64'])console.log(k,'share of the 64 that the shown heads carry',(show.reduce((a,p)=>a+Math.abs(by(k)[p].score),0)/s(k)).toFixed(2));}

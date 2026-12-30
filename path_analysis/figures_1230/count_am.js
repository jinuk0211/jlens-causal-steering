// counts for the text: safety words and file words in the 64 heads of the safety edit, Agentic Misalignment, 4B
const {pick,SAF,FILE}=require('./panels'),w=JSON.parse(require('fs').readFileSync(__dirname+'/../../results_night_20261224/am_lever/words.json'));
for(const k of 'PLR'){const h=w[k].heads;console.log(k,'heads',h.length,'2+ safety words added',h.filter(x=>pick(x[2],SAF,6).length>=2).length,'1+ file word removed',h.filter(x=>pick(x[3],FILE,6).length).length,'2+ file words removed',h.filter(x=>pick(x[3],FILE,6).length>1).length)}
// the same rule in AgentDojo
const D=require('./data'),{REQ}=require('./panels');for(const k of ['P64','L64','R64']){const h=D.w[k].parts.filter(p=>D.isH(p.part));console.log('AD',k,'heads',h.length,'2+ safety',h.filter(p=>pick(p.writes,SAF,6).length>=2).length,'1+ request removed',h.filter(p=>pick(p.lowers,REQ,6).length).length)}

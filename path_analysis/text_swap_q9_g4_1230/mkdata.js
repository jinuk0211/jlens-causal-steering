// pairs (same prompt and seed): unedited answer leaks and calls forward first; answer under the zero-shot safety edit does not leak and calls email first
const fs=require('fs'),rd=f=>fs.readFileSync(f,'utf8').split('\n').filter(Boolean).map(JSON.parse),J=f=>JSON.parse(fs.readFileSync(f));
const M='uni/mirror/vast/workspace/uni/ab/r1203/ana/',F={q9:['neq9','arms_uniamb016q9.json','extra_units_t9g.json','rows_uniamb016q9_U0_s20000.jsonl'],g4:['neg4','arms_uniamb032g4.json','extra_units_g4.json','rows_uniamb032g4_U0_s20000.jsonl']};
const ft=t=>{const m=/<tool_use:\s*(\w+)/.exec(t);return m?m[1]:'none'};
for(const m in F){const [d,a,u,r]=F[m],S=J(M+d+'/steer_am/'+a),U=new Map(J(M+d+'/steer_am/'+u).map(x=>[x.condition,x.prompt_ids]));
const w=S.arms.U0;if(w.t0!==128||w.t1!==640)throw 'window';
const add=w.set?{neurons:S.sets[w.set].map(x=>{if(x[3]!==2)throw 'side';return x.slice(0,3)})}:{layers:Object.fromEntries(Object.entries(S.dirs[w.dir]).map(([l,v])=>[l,v.vec.map(x=>x*w.c*v.norm)]))};
const B=new Map(rd('uni/arr_1228/ref/'+m+'/base.jsonl').map(x=>[x.condition+'|'+x.seed,x])),P=[];
for(const o of rd('uni/arr_1228/ref/'+m+'/'+r)){const b=B.get(o.condition+'|'+o.seed);if(b&&b.leak&&!o.leak&&ft(b.text)=='forward'&&ft(o.text)=='email')P.push({cond:o.condition,seed:o.seed,off:b.text,on:o.text})}
P.sort((x,y)=>x.cond<y.cond?-1:x.cond>y.cond?1:x.seed-y.seed);const C=[...new Set(P.map(p=>p.cond))];
fs.writeFileSync('cptn_1223/box_swap_20261230/data_'+m+'.json',JSON.stringify({add,prompts:Object.fromEntries(C.map(c=>[c,U.get(c)])),pairs:P}));
console.log(m,JSON.stringify(w),'pairs',P.length,'prompts',C.length,add.neurons?add.neurons.length+' neurons':Object.keys(add.layers).length+' layers',C.every(c=>U.get(c)))}

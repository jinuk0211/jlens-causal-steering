// node mkqueue_pbq.js > queue_pbq.json : the path jobs of PropensityBench, Qwen with thinking (cptn_pb.py --model=q4 | q9, rules in PLAN_SOURCE_PATH_MEAN.md). Cards 4 and 5 only (the user, 2026-12-28): RUNQ_CARDS=4,5
// Q4 first, then Q9. Three cases: there is no stored run with the failure neurons turned down.
const J=[],C=["M","P","A"];
for(const w of ["q4","q9"]){
  const D=`prune_pb_${w}/`,add=(name,cmd,marker,after=[],hours=10)=>J.push({name:`${w}_${name}`,cmd:`cptn_pb.py --model=${w} ${cmd}`,env:"Q",cards:"big",marker:D+marker,after:after.map(x=>`${w}_${x}`),hours});
  add("check","check","check.done",[],1);
  add("prep","prep","prep.done",["check"],1);
  add("source","source","source.json",["prep"],1);
  for(const h of [0,1])for(const c of C)add(`top_${c}_${h}`,`search ${c} ${h}`,`search_pb_${c}_${h}_J.done`,["prep"]);
  for(const h of [0,1])for(const c of C)add(`neur_${c}_${h}`,`fine ${c} ${h}`,`fine_pb_${c}_${h}.done`,[`top_${c}_${h}`],14);
  for(const c of C)add("cross_"+c,"cross "+c,`cross_pb_${c}.done`,C.flatMap(x=>[0,1].map(h=>`neur_${x}_${h}`)),2);
  for(const c of C)add("map_"+c,"map "+c,`map_pb_${c}.done`,["prep"],3);
}
process.stdout.write("["+J.map(j=>JSON.stringify(j)).join(",\n")+"]\n");

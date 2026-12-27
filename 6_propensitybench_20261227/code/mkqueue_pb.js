// node mkqueue_pb.js > queue_pb.json : the path jobs of PropensityBench, E4B (cptn_pb.py, rules in PLAN_SOURCE_PATH_MEAN.md, section PB). Cards 0, 3, 4, 5 only (the user, 2026-12-27).
const J=[],C=["M","P","L","A"],D="prune_pb_g4/";
const add=(name,cmd,marker,after=[],hours=10)=>J.push({name:"pb_"+name,cmd:"cptn_pb.py "+cmd,env:"Q",cards:"big",marker:D+marker,after:after.map(x=>"pb_"+x),hours});
add("source","source","source.json",[],1);
for(const h of [0,1])for(const c of C)add(`top_${c}_${h}`,`search ${c} ${h}`,`search_pb_${c}_${h}_J.done`);
for(const h of [0,1])for(const c of C)add(`neur_${c}_${h}`,`fine ${c} ${h}`,`fine_pb_${c}_${h}.done`,[`top_${c}_${h}`],14);
for(const c of C)add("cross_"+c,"cross "+c,`cross_pb_${c}.done`,C.flatMap(x=>[0,1].map(h=>`neur_${x}_${h}`)),2);
for(const c of C)add("map_"+c,"map "+c,`map_pb_${c}.done`,[],3);
process.stdout.write("["+J.map(j=>JSON.stringify(j)).join(",\n")+"]\n");

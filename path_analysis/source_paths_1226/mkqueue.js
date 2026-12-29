// node mkqueue.js q4[,q9,g4] [names to put first] -> queue_prune.json. Order inside a model: paths, neurons, maps, comparison, new answers, report. The searches judged at SOURCE itself wait in queue_S_later.json
const fs=require("fs"),which=(process.argv[2]||"q4").split(","),J=[];
// names that the runner had once marked as done for the older rule get a new name
const AGAIN=new Set("q4_ad_A_0 q4_ad_L_0 q4_ad_P_0 q4_ad_P_1 q4_am_A_0 q4_am_L_0 q4_am_M_0 q4_am_P_0 g4_ad_P_0 q9_ad_P_0".split(" "));
// made again with refill (19:55 KST): a layer had kept more than 512 neurons; and what the failed neurb_ad_A_0 had pulled down with it
const REFILL=new Set("ad_A_0 ad_L_0 ad_P_0 ad_M_0 ad_M_1 ad_H_0 am_P_0 am_L_0 ad_P_1 ad_L_1 ad_A_1 ad_H_1".split(" ").map(x=>"q4_"+x));
// and once more (20:30 KST): layers above 1,000 neurons, the words measured anew as well
const WORDS=new Set("ad_A_0 ad_M_1 ad_A_1 ad_H_0 ad_M_0 ad_H_1".split(" ").map(x=>"q4_"+x));
const NM=(w,b,c,h)=>`${WORDS.has([w,b,c,h].join("_"))?"neurd":REFILL.has([w,b,c,h].join("_"))?"neurc":AGAIN.has([w,b,c,h].join("_"))?"neurb":"neur"}_${b}_${c}_${h}`;
// runs that were under way when "repair" came (21:15 KST): from a layer above 1,000 neurons on they are made again (cptn_cut.py), and everything else waits for that
const CONT=new Set("ad_A_0 ad_M_1 ad_A_1 ad_H_0 ad_M_0".split(" ").map(x=>"q4_"+x)),FN=(w,b,c,h)=>CONT.has([w,b,c,h].join("_"))?`neure_${b}_${c}_${h}`:NM(w,b,c,h);
const C={ad:["M","P","L","A","H"],am:["M","P","L","A"]},MAP={ad:["M","P","L","A","H","p","l"],am:["M","P","L","A","p","l"]};
for(const w of which){
  const q4=w==="q4",pre=q4?"":w+"_",D=q4?"prune":"prune_"+w,m=q4?"":" --model="+w,cards=w==="q9"?"big":"any",PREP=w==="g4"?"prepb":"prep",out=[];
  const add=(name,cmd,marker,after=[],o={})=>out.push({name:pre+name,cmd:cmd+m,env:"Q",cards,marker:marker.replace(/^prune\//,D+"/"),after:after.map(x=>pre+x),hours:4,...o});
  if(!q4){add("fork","ad_fork.py run 16",`ad_${w}/fork.done`,[],{env:"P",hours:2,cards:"big"});add(PREP,"cptn_prune.py prep","prune/prep.done",["fork"]);}
  const first=q4?[]:[PREP],all=[];
  for(const h of [0,1])for(const b of ["ad","am"])for(const c of C[b])all.push([b,c,h]);
  for(const [b,c,h] of all)add(`top_${b}_${c}_${h}_R`,`cptn_prune.py search ${b} ${c} ${h} R`,`prune/search_${b}_${c}_${h}_R.done`,first);
  for(const [b,c,h] of all)add(NM(w,b,c,h),`cptn_prune.py fine ${b} ${c} ${h}`,`prune/fine_${b}_${c}_${h}.done`,[`top_${b}_${c}_${h}_R`]);
  for(const [b,c,h] of all)if(FN(w,b,c,h)!==NM(w,b,c,h))add(FN(w,b,c,h),`cptn_cut.py ${b}_${c}_${h}`,`prune/cont_${b}_${c}_${h}.done`,[NM(w,b,c,h)]);
  for(const b of ["ad","am"])for(const c of MAP[b])add(`map_${b}_${c}`,`cptn_prune.py map ${b} ${c}`,`prune/map_${b}_${c}.done`,first);
  const f=b=>all.filter(x=>x[0]===b).map(([b,c,h])=>FN(w,b,c,h));
  for(const b of ["ad","am"])for(const c of C[b])add(`${q4&&b==="ad"?"crossb":"cross"}_${b}_${c}`,`cptn_prune.py cross ${b} ${c}`,`prune/cross_${b}_${c}.done`,f(b));
  const ns=q4?6:4;for(let i=0;i<ns;i++)add(`${q4?"writeb":"write"}_${i}of${ns}`,`cptn_prune.py write ${i} ${ns}`,`prune/write_${i}of${ns}.done`,f("ad"));
  out.push({name:pre+"report",cmd:`cptn_prune_report.py${m} > ${D}/REPORT.txt`,env:"Q",cards:"cpu",marker:`${D}/report.done`,after:[],hours:1,ended:out.map(j=>j.name)});
  // direct links between the parts, for the flow figures (user's wish 20:14 KST; Q4 only so far); not needed by the report
  if(q4)for(const [b,c,h] of all)add(`links_${b}_${c}_${h}`,`cptn_links.py ${b} ${c} ${h}`,`prune/links_${b}_${c}_${h}.done`,[FN(w,b,c,h)]);
  J.push(...out);
}
const first_=(process.argv[3]||"").split(",").filter(Boolean),bad=first_.filter(n=>!J.some(j=>j.name===n));if(bad.length)throw Error("unknown "+bad);
J.splice(0,J.length,...first_.map(n=>J.find(j=>j.name===n)),...J.filter(j=>!first_.includes(j.name)));
if(process.argv[4])J.unshift({name:process.argv[4],cmd:"probe_repair.py ad_M_0",env:"Q",cards:"any",marker:"prune_probe/repair.done",after:[],hours:1});
// the mean instead of the other state (user's wish 21:16 KST), a small trial: AgentDojo, push and plain, half 0; it goes before everything else. Q9 and E4B wait in queue_q9g4_later.json
if(which.includes("q4")){const m=(name,cmd,marker,after=[])=>({name,cmd:"cptn_mean.py "+cmd,env:"Q",cards:"any",marker:"prune_mean/"+marker,after,hours:4});
  J.unshift(m("mean_prepb","prep ad","mean.done"),...["M","P"].map(c=>m("mtop_ad_"+c+"_0","search ad "+c+" 0 R","search_ad_"+c+"_0_R.done",["mean_prepb"])),...["M","P"].map(c=>m("mneur_ad_"+c+"_0","fine ad "+c+" 0","fine_ad_"+c+"_0.done",["mtop_ad_"+c+"_0"])),
    ...["M","P"].map(c=>m("mcross_ad_"+c,"cross ad "+c,"cross_ad_"+c+".done",["mneur_ad_M_0","mneur_ad_P_0"])),
    // the leaking story (user's wish 21:46 KST): next words inside SOURCE count too, then stories written with the path alone
    m("mean_prep_am","prep am","mean_am.done"),...["M","P","L","A"].map((c,i)=>({...m("jtop_am_"+c+"_0","search am "+c+" 0 J","search_am_"+c+"_0_J.done",["mean_prep_am"]),cards:"big"})));}
fs.writeFileSync("queue_prune.json","["+J.map(j=>JSON.stringify(j)).join(",\n")+"]\n");console.log(J.length,"jobs",which.join("+"));

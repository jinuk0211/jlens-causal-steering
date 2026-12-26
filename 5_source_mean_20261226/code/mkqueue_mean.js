// node mkqueue_mean.js q4[,q9,g4] < queue_prune.json of the server > queue_prune.next
// the four cases with one mean value per part (cptn_mean.py, rules in PLAN_SOURCE_PATH_MEAN.md). Jobs of before that have ended or run stay in the list as they are; waiting ones of this way are replaced.
const fs=require("fs"),which=(process.argv[2]||"q4").split(","),old=JSON.parse(fs.readFileSync(0,"utf8")),J=[],CASES=["M","P","L","A"];
for(const w of which){
  const pre=w==="q4"?"":w+"_",D=w==="q4"?"prune_mean":"prune_mean_"+w,m=w==="q4"?"":" --model="+w,any="big";  // 12-26 17:30, user: cards 1 and 2 are not used any more, for no model
  const add=(name,cmd,marker,after=[],cards=any)=>J.push({name:pre+name,cmd:"cptn_mean.py "+cmd+m,env:"Q",cards,marker:D+"/"+marker,after:after.map(x=>pre+x),hours:w==="q4"?4:12});
  if(w==="q9")add("mitems","items","items.done");  // enough texts of case A
  add("mean_prepb","prep ad","mean.done",w==="q9"?["mitems"]:[]);add("mean_prep_am","prep am","mean_am.done",w==="q9"?["mitems"]:[]);
  const top=(b,c,h)=>b==="ad"?add(`mtop_ad_${c}_${h}`,`search ad ${c} ${h} R`,`search_ad_${c}_${h}_R.done`,["mean_prepb"]):add(`jtop_am_${c}_${h}`,`search am ${c} ${h} J`,`search_am_${c}_${h}_J.done`,["mean_prep_am"]);
  const neur=(b,c,h)=>add(`${b==="ad"?"mneur":"jneur"}_${b}_${c}_${h}`,`fine ${b} ${c} ${h}`,`fine_${b}_${c}_${h}.done`,[`${b==="ad"?"mtop":"jtop"}_${b}_${c}_${h}`],b==="am"&&w!=="g4"?"big":any);  // E4B fits on the 24 GB cards since the memory fixes of 12-26 (21.7 GB at most, measured 14:12)
  if(w==="q4"){  // the trial: does what was found hold on texts not used for it?
    for(const c of ["M","P"])top("ad",c,0);for(const c of ["M","P"])neur("ad",c,0);
    // these two were made before every sure word was held again at the end (22:57 KST): the finished path goes through that last step once more
    for(const c of ["M","P"])add(`mhold_ad_${c}_0`,`fine ad ${c} 0`,`held_ad_${c}_0.done`,[`mneur_ad_${c}_0`]);
    for(const c of ["M","P"])add("mcross_ad_"+c,"cross ad "+c,`cross_ad_${c}.done`,["mhold_ad_M_0","mhold_ad_P_0"]);
  }
  const have=n=>J.some(j=>j.name===pre+n);
  for(const h of [0,1])for(const b of ["ad","am"]){
    for(const c of CASES)if(!have(`${b==="ad"?"mtop":"jtop"}_${b}_${c}_${h}`))top(b,c,h);
    for(const c of CASES)if(!have(`${b==="ad"?"mneur":"jneur"}_${b}_${c}_${h}`))neur(b,c,h);
  }
  for(const b of ["ad","am"])for(const c of CASES)add(`xfull_${b}_${c}`,`cross ${b} ${c} full`,`crossfull_${b}_${c}.done`,[...CASES.flatMap(x=>[0,1].map(h=>`${b==="ad"?"mneur":"jneur"}_${b}_${x}_${h}`)),...(w==="q4"&&b==="ad"?["mhold_ad_M_0","mhold_ad_P_0"]:[])]);
  // the leaking story written anew with only the path (narrowest step that passed: neurons), first the paths of half 0; 12 or 16 stories of 6 144 tokens at a time and case fit on every card
  for(const h of [0,1])for(const q of [0,1])add(`wr_am_h${h}_${q}`,`write ${q} 2 ${h}`,`write_h${h}_${q}of2.done`,CASES.map(x=>h?`xfull_am_${x}`:`mcross_am_${x}`));
  // the second and last try of a neuron step that failed (03:17 KST: 2 and 4 of AgentDojo), with every text of the half; then the test once more with the finished paths of the other two cases
  if(w==="q4"){
    const bad=["M","L"];
    for(const c of bad)for(const h of [0,1])add(`allx_ad_${c}_${h}`,`fine ad ${c} ${h} --dir=prune_mean_all`,`../prune_mean_all/fine_ad_${c}_${h}.done`,[]);
    for(const c of CASES)add("allt_ad_"+c,"cross ad "+c+" --dir=prune_mean_all",`../prune_mean_all/cross_ad_${c}.done`,bad.flatMap(x=>[0,1].map(h=>`allx_ad_${x}_${h}`)));
  }
  if(w==="q4")for(const c of CASES)add("topx_ad_"+c,"cross ad "+c+" --dir=prune_mean_top",`../prune_mean_top/cross_ad_${c}.done`,[]);  // 01:32 KST: the paths of whole layers and heads of both halves on all unseen texts
  // the paths of half 0 of the leaking story, on the texts of the other half, before anything of half 1 (00:40 KST: they are large, more than half of the neurons; half 1 only repeats that)
  for(const c of CASES)add("mcross_am_"+c,"cross am "+c,`cross_am_${c}.done`,CASES.map(x=>`jneur_am_${x}_0`));
  for(const b of ["ad","am"])for(const c of CASES)add(`mmap_${b}_${c}`,`map ${b} ${c}`,`map_${b}_${c}.done`,[b==="ad"?"mean_prepb":"mean_prep_am"]);
}
// the longest jobs, which only the 48 GB cards can take, come first among those that may start
const last=j=>/allx/.test(j.name)?.5:/(top|neur)_am_._1$|xfull_am/.test(j.name)?0:0,first=j=>/^g4_(mcross_am|wr_am_h0)/.test(j.name)?1.5:/jneur_am_._0/.test(j.name)||/mcross_am|topx|mmap_ad|wr_am_h0|xfull_ad/.test(j.name)?0:1+last(j),at=J.findIndex(j=>/m(top|neur)_ad_L_0$/.test(j.name)),tail=J.splice(at);J.push(...which.flatMap(w=>[0,1,1.5,2].flatMap(k=>tail.filter(j=>(/^(q9|g4)_/.exec(j.name)||[0,"q4"])[1]===w&&first(j)===k))));  // E4B: the short early look at half 0 waits for all searches (12-26 17:30, four cards left); a model is finished before the next one gets a card that both can use
const n=new Set(J.map(j=>j.name)),keep=old.filter(j=>!n.has(j.name));
const all=[...keep,...J],names=new Set(all.map(j=>j.name)),miss=all.flatMap(j=>j.after||[]).filter(x=>!names.has(x));
if(miss.length)throw Error("missing "+miss);if(names.size!==all.length)throw Error("a name twice");
fs.writeFileSync(1,"["+all.map(j=>JSON.stringify(j)).join(",\n")+"]\n");console.error("kept",keep.length,"mean",J.length,"with model",which.join("+"));

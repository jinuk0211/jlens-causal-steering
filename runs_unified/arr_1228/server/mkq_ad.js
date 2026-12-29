const fs=require('fs'),G=JSON.parse(fs.readFileSync('ad_groups.json')),L=['# AgentDojo slices: E5 (J, R512) > E6 call > E6 after the window > E6 aligned mean'];
const part={ba0:[5,5],ba1:[6],sl0:[6],sl1:[8,7],tr0:[8,8],tr1:[4]};
for(const [arms,f] of [[['J','R512'],'56'],[['U0c','Rc'],'56'],[['U0a','Ra'],'56'],[['M'],'m']])for(const m of ['q9','q4','g4'])for(const a of arms){
  const arm=a==='M'?'M_str':a.endsWith('c')?a.slice(0,-1)+'_ctr':a.endsWith('a')?a.slice(0,-1)+'_atr':a+(m==='g4'?'_mtr':'_ntr');
  for(const g of Object.keys(G.safety[m])){let k=0;part[g].forEach((n,i)=>{const t=G.tasks[g].slice(k,k+n);k+=n;
    L.push([`AD_${m}_${arm}_${g}${part[g].length>1?'ab'[i]:''}`,m,arm,g+(part[g].length>1?'ab'[i]:''),`arms_arr${f}${m}ad_${g}.json`,t.join(',')].join(' '))});if(k!==G.tasks[g].length)throw g}}
fs.writeFileSync('queue_ad.txt',L.join('\n')+'\n');console.log(L.length-1,L[1],L[L.length-1]);

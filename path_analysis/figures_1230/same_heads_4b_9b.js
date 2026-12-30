// are the heads chosen on 9B the same numbers as on 4B? chance = random heads in the same layers (keeps the layer counts of 9B). node same_heads_4b_9b.js
const fs=require('fs'),r=f=>JSON.parse(fs.readFileSync(__dirname+'/../../'+f)),A=r('results_night_20261224/ad_path/sets.json').sets,B=r('box_adq9_20261229/tr/ad/sets.json').sets;
const heads=s=>s.filter(x=>x[1]).map(x=>[x[0],x[2]]);let seed=7;const rnd=()=>{seed=(seed*1103515245+12345)%2147483648;return seed/2147483648};
// heads per layer from every head number that appears in either file
const mx={};for(const S of [A,B])for(const k in S)for(const [l,g,j] of S[k])if(g)mx[l]=Math.max(mx[l]||0,j+1);console.log('largest head number + 1 per layer',JSON.stringify(mx));
const nh=l=>mx[l]>16?32:16;
const cmp=(p,q,A1=A,B1=B)=>{const P=new Set(heads(A1[p]).map(String)),Q=heads(B1[q]),o=Q.filter(x=>P.has(String(x))).length,by={};Q.forEach(([l])=>by[l]=(by[l]||0)+1);let m=0,ge=0,N=20000;
 for(let t=0;t<N;t++){let c=0;for(const l in by){const n=nh(l),a=[...Array(n).keys()];for(let i=0;i<by[l];i++){const j=i+Math.floor(rnd()*(n-i));[a[i],a[j]]=[a[j],a[i]];c+=P.has(l+','+a[i])}}m+=c;ge+=c>=o}
 console.log(`4B ${p} (${P.size} heads) and 9B ${q} (${Q.length}): ${o} the same, chance in the same layers ${(m/N).toFixed(1)}, p ${(ge+1)/(N+1)<.0001?'<.0001':((ge+1)/(N+1)).toFixed(4)}`)};
for(const [p,q] of [['P64','P64'],['L64','L64'],['bad64','bad64'],['good64','good64'],['bad64','good64'],['good64','bad64']])cmp(p,q);
cmp('R64','R64');cmp('P64','bad64');cmp('L64','bad64');
// Agentic Misalignment: heads of the safety edit (4B: src_sets M64, 9B: two halves of the prompts)
const A2=r('results_night_20261224/out/src_sets.json').sets,B2=r('box_adq9_20261229/tr/am/sets.json').sets,V=r('results_night_20261224/ad_path/vote_sets.json');for(const k in B2)cmp('M64',k,A2,B2);{const a=new Set(heads(B2.own_for1).map(String));console.log('9B halves share',heads(B2.own_for0).filter(x=>a.has(String(x))).length)}
const L2=r('results_night_20261224/am_lever/src2_sets.json');for(const k in B2)cmp('L64',k,L2,B2);
const bs=S=>{const L=new Set(heads(S.L64).map(String));return heads(S.P64).map(String).filter(x=>L.has(x))},a=bs(A),b=new Set(bs(B));console.log('in both edits: 4B',a.length,'9B',b.size,'in both models',a.filter(x=>b.has(x)).length);

const {load,cut,W}=require('./lib3.js');
// how long the effect of each edit lasts after the window: rates per 1000 tokens in 256-token bins, reasoning before the first tool call
const T=r=>{const q=r.text.search(/<tool_use:/i);return q<0?r.n:q*r.n/r.text.length};
for(const m of ['q9','q4','g4']){const A=load(m),K=Object.keys(A);for(const w of ['files','safety','forward']){console.log('\n'+m+' '+w+' /1000 '.padEnd(14)+K.map(k=>k.padStart(8)).join(''));for(const [a,b] of [[0,128],[128,384],[384,640],[640,896],[896,1152],[1152,1408]])console.log(`  ${a}-${b}`.padEnd(16),K.map(k=>{let c=0,t=0;for(const r of A[k]){const e=Math.min(b,T(r));if(e<=a)continue;const s=cut(r,a,e);c+=(s.match(W[w])||[]).length;t+=e-a}return (1000*c/t).toFixed(1).padStart(8)}).join(''))}}

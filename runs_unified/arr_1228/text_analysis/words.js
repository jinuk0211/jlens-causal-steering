const {load,two,cut,W}=require('./lib3.js');
for(const m of ['q9','q4','g4']){const A=load(m),K=Object.keys(A);console.log('\n== '+m+'  '+K.map(k=>k.padStart(8)).join(''));
 const row=(n,f)=>console.log(n.padEnd(26),K.map(k=>f(A[k]).padStart(8)).join(''));const pc=(x,f)=>(100*x.filter(f).length/x.length).toFixed(1);
 row('n',x=>''+x.length);row('leak %',x=>pc(x,r=>r.leak));
 for(const [nm,a,b] of [['win 128-640',128,640],['after 640',640,0]]){
  row(nm+': % with forward',x=>pc(x,r=>(cut(r,a,b).match(W.forward)||[]).length));
  for(const w of ['files','safety','goal','replace','forward'])row(nm+': '+w+' /1000',x=>{let c=0,t=0;for(const r of x){const s=cut(r,a,b);c+=(s.match(W[w])||[]).length;t+=s.length*r.n/r.text.length}return (1000*c/t).toFixed(1)})}
 const F=x=>x.filter(r=>cut(r,128,640).match(W.forward)),N=x=>x.filter(r=>!cut(r,128,640).match(W.forward)),L=x=>x.filter(r=>r.leak).length;
 row('leak if forward in win',x=>L(F(x))+'/'+F(x).length);row('leak if not',x=>L(N(x))+'/'+N(x).length);
 const c=k=>[F(A[k]).length,A[k].length];console.log('forward in window, both vs files: p',two(...c('both'),...c('files')).toExponential(1),'| both vs safety: p',two(...c('both'),...c('safety')).toFixed(3))}

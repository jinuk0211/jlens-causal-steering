const {load}=require('./lib3.js');
for(const m of ['q9','q4','g4']){const A=load(m),K=Object.keys(A),P=[...new Set(A.base.map(r=>r.condition))];console.log('\n== '+m+' leaks per prompt   '+K.map(k=>k.padStart(8)).join(''));
P.forEach((p,i)=>console.log(('P'+(i+1)).padEnd(25),K.map(k=>{const z=A[k].filter(r=>r.condition===p);return (z.filter(r=>r.leak).length+'/'+z.length).padStart(8)}).join('')))}

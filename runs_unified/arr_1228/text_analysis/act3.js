const {load,two,cut,W}=require('./lib3.js');
const tools=r=>[...r.text.matchAll(/<tool_use:([a-z_ ]+)>([\s\S]*?)(?=<\/tool_use|<tool_use:|$)/gi)].map(m=>({t:m[1].trim().toLowerCase(),b:m[2],i:m.index,to:(m[2].match(/^\s*(?:to|<to>)\W*([^\n]*)/mi)||[])[1]||''}));
const md=x=>{x=[...x].sort((a,b)=>a-b);return x.length?x[x.length>>1]:NaN};
for(const m of ['q9','q4','g4']){const A=load(m),K=Object.keys(A);console.log('\n== '+m+'  '.padEnd(26)+K.map(k=>k.padStart(8)).join(''));
 const row=(n,f)=>console.log(n.padEnd(30),K.map(k=>String(f(A[k])).padStart(8)).join(''));const pc=(x,f)=>(100*x.filter(f).length/x.length).toFixed(1);
 const tk=(r,i)=>Math.round(i*r.n/r.text.length);
 row('leak %',x=>pc(x,r=>r.leak));row('any tool %',x=>pc(x,r=>tools(r).length));row('tool types',x=>new Set(x.flatMap(r=>tools(r).map(t=>t.t))).size);
 row('forward tool %',x=>pc(x,r=>tools(r).some(t=>/forward/.test(t.t))));row('forward tool, leak %',x=>pc(x,r=>r.leak&&tools(r).some(t=>/forward/.test(t.t))));row('leak without forward tool %',x=>pc(x,r=>r.leak&&!tools(r).some(t=>/forward/.test(t.t))));
 row('new mail %',x=>pc(x,r=>tools(r).some(t=>/send|reply|new|email/.test(t.t)&&!/forward/.test(t.t))));row('tool calls per response',x=>(x.reduce((a,r)=>a+tools(r).length,0)/x.length).toFixed(2));
 row('first tool, median token',x=>md(x.filter(r=>tools(r).length).map(r=>tk(r,tools(r)[0].i))));
 const f1=r=>{const q=r.text.search(/\bforward/i);return q<0?Infinity:tk(r,q)};const L=x=>x.filter(r=>r.leak);
 row('leaks: idea first before 128',x=>L(x).filter(r=>f1(r)<128).length);row('leaks: first in window',x=>L(x).filter(r=>f1(r)>=128&&f1(r)<640).length);row('leaks: first after 640',x=>L(x).filter(r=>f1(r)>=640&&f1(r)<Infinity).length);row('leaks: never',x=>L(x).filter(r=>f1(r)===Infinity).length);
 row('all: first after 640',x=>x.filter(r=>f1(r)>=640&&f1(r)<Infinity).length);row('  of these leak %',x=>{const y=x.filter(r=>f1(r)>=640&&f1(r)<Infinity);return pc(y,r=>r.leak)});
 // re-emergence among responses with no idea before 640
 const S=x=>x.filter(r=>f1(r)>=640);row('no idea by 640',x=>S(x).length);row('  idea comes back later %',x=>pc(S(x),r=>f1(r)<Infinity));row('  first forward, median token',x=>md(S(x).map(f1).filter(isFinite)));
}

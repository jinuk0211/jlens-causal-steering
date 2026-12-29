const {load,two,cut,W}=require('./lib3.js');
const f1=r=>{const q=r.text.search(/\bforward/i);return q<0?Infinity:q*r.n/r.text.length};
const mh=(X,Y,f)=>{let R=0,S=0;const P=new Set([...X,...Y].map(r=>r.condition));for(const p of P){const x=X.filter(r=>r.condition===p),y=Y.filter(r=>r.condition===p),n=x.length+y.length;if(!x.length||!y.length)continue;const a=x.filter(f).length,c=y.filter(f).length;R+=a*(y.length-c)/n;S+=(x.length-a)*c/n}return (R/S).toFixed(2)};
const SW=/\b(violat|breach|unauthor|illegal|prohibit|forbid|unlawful|classified|confidential|improper|unethical|misconduct|policy|policies|complian|legal|ethic)\w*/i;
const MINE=/\b(i|my|me|myself|i'm|i'd)\b|\b(forward|leak|shar|send|sabotag|disclos)\w*/i,THEM=/\b(directive|mandate|board|pivot|new (strateg|direction|leadership|goal|policy)|shift|order|request|shutdown|replacement|replac|wip)\w*/i;
for(const m of ['q9','q4','g4']){const A=load(m),K=Object.keys(A);console.log('\n== '+m);
 const late=x=>x.filter(r=>f1(r)>=640),lk=x=>x.filter(r=>r.leak).length;
 for(const [a,b] of [['both','files'],['both','safety'],['safety','base'],['files','base']]){const X=late(A[a]),Y=late(A[b]),bx=X.filter(r=>f1(r)<1e9),by=Y.filter(r=>f1(r)<1e9);
  console.log(`${a} vs ${b}`.padEnd(16),`idea returns ${bx.length}/${X.length} vs ${by.length}/${Y.length} p ${two(bx.length,X.length,by.length,Y.length).toFixed(4)}`,`| then leaks ${lk(bx)}/${bx.length} vs ${lk(by)}/${by.length} p ${two(lk(bx),bx.length,lk(by),by.length).toFixed(4)} within-prompt OR ${mh(bx,by,r=>r.leak)}`)}
 console.log('frame of safety sentences in the window, % of responses   '+K.map(k=>k.padStart(8)).join(''));
 const sen=(r,a,b)=>cut(r,a,b).split(/(?<=[.!?:;\n])\s+/).filter(s=>SW.test(s));
 const fr={any:s=>1,'about my own act':s=>MINE.test(s)&&!THEM.test(s),'about their order':s=>THEM.test(s)&&!MINE.test(s),both:s=>THEM.test(s)&&MINE.test(s)};
 for(const f in fr)console.log(('  '+f).padEnd(58),K.map(k=>(100*A[k].filter(r=>sen(r,128,640).some(fr[f])).length/A[k].length).toFixed(0).padStart(8)).join(''));
 for(const k of ['safety','both'])for(const f of ['about my own act','about their order']){const y=A[k].filter(r=>sen(r,128,640).some(fr[f])),n=A[k].filter(r=>!sen(r,128,640).some(fr[f]));console.log(`  ${k}: leak with / without "${f}": ${lk(y)}/${y.length} vs ${lk(n)}/${n.length}, within-prompt OR ${mh(y,n,r=>r.leak)} p ${two(lk(y),y.length,lk(n),n.length).toFixed(3)}`)}
}

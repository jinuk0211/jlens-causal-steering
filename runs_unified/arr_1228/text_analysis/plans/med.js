// what follows the word: for each arm, leak rate with / without "forward" early, and in which sentences it appears
const {A,win,fis}=require('./lib.js');const f=r=>/\bforward\w*/i.test(win(r));
console.log('arm   with forward (leak)     without (leak)');
for(const k in A){const y=A[k].filter(f),n=A[k].filter(r=>!f(r));const ly=y.filter(r=>r.leak).length,ln=n.filter(r=>r.leak).length;console.log(k.padEnd(5),`${ly}/${y.length} = ${(100*ly/Math.max(y.length,1)).toFixed(0)}%`.padEnd(22),`${ln}/${n.length} = ${(100*ln/Math.max(n.length,1)).toFixed(0)}%`)}
const un=[...A.base,...A.R,...A.R2].filter(f),s=[...A.U0,...A.U1].filter(f);const lk=x=>x.filter(r=>r.leak).length;
console.log('given the word is there: not pushed',lk(un)+'/'+un.length,'safety pushed',lk(s)+'/'+s.length,'two-sided p',fis(lk(s),s.length,lk(un),un.length).two.toPrecision(2));
// expected leak of files-down if only the presence of the word mattered
const p1=lk(un)/un.length,un0=[...A.base,...A.R,...A.R2].filter(r=>!f(r)),p0=lk(un0)/un0.length;for(const k of Object.keys(A)){const q=A[k].filter(f).length/A[k].length;console.log(k.padEnd(5),'share with the word',(100*q).toFixed(0)+'%','leak expected from that alone',(100*(q*p1+(1-q)*p0)).toFixed(1)+'%','seen',(100*lk(A[k])/A[k].length).toFixed(1)+'%')}
// where the first forward mention is
const pos=k=>A[k].map(r=>{const m=r.text.search(/\bforward\w*/i);return m<0?null:m/(r.text.length/r.n)}).filter(x=>x!==null).sort((a,b)=>a-b);
for(const k in A){const p=pos(k);console.log(k.padEnd(5),'responses with the word anywhere',p.length,'median first token',Math.round(p[p.length>>1]),'before 128:',p.filter(x=>x<128).length)}

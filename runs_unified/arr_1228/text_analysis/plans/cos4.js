const fs=require('fs');const D='../arr_1228/ref/g4/';const g=f=>JSON.parse(fs.readFileSync(D+f,'utf8'));const A=g('arms_uniamb032g4.json').dirs,p=g('arms_unip4amb032g4.json').dirs.Dn,J=g('arms_arr56_g4.json').dirs;const a=A.U0,j=J.J;
const s=Object.values(a)[0];console.log(typeof s,s.length,String(s).slice(0,40));
const dec=x=>{if(typeof x!=='string')return Array.isArray(x)?x:Object.values(x);const b=Buffer.from(x,'base64');const n=b.length;return [...new Float32Array(b.buffer.slice(b.byteOffset,b.byteOffset+n))]};
const dot=(x,y)=>{let s=0;for(let i=0;i<x.length;i++)s+=x[i]*y[i];return s};console.log('dim as float32',dec(s).length);
const cmp=(n,x,y)=>{let P=0,Q=0,X=0,o=[];for(const l of [...new Set([...Object.keys(x),...Object.keys(y)])].sort((u,v)=>u-v)){const u=x[l]&&dec(x[l]),v=y[l]&&dec(y[l]);if(u)P+=dot(u,u);if(v)Q+=dot(v,v);if(u&&v){const d=dot(u,v);X+=d;o.push('L'+l+' '+(d/Math.sqrt(dot(u,u)*dot(v,v))).toFixed(2))}}console.log(n,'overall',(X/Math.sqrt(P*Q)).toFixed(3),'|',o.join(' '))};
cmp('safety up . files down',a,p);cmp('random . files down',A.R,p);cmp('safety . random',a,A.R);cmp('joint . safety',j,a);cmp('joint . files down',j,p);

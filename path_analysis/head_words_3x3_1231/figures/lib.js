const fs=require('fs'),cp=require('child_process'),path=require('path');
const C={ink:'#1F2937',mute:'#667085',line:'#D5DAE1',blue:'#257DE0',blueD:'#0F4FA0',orange:'#F47230',orangeD:'#A83E08',soft:'#F6F8FA'};
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;');
const T=(x,y,s,o={})=>`<text x="${(+x).toFixed(1)}" y="${(+y).toFixed(1)}" font-size="${o.s||17}" font-weight="${o.w||400}" fill="${o.c||C.ink}" text-anchor="${o.a||'start'}"${o.i?' font-style="italic"':''}${o.halo?` stroke="#fff" stroke-width="${o.halo}" stroke-linejoin="round" paint-order="stroke"`:''}>${s&&s.raw||esc(s)}</text>`;
// band from (x0,a0..a1) to (x1,b0..b1)
const band=(x0,a0,a1,x1,b0,b1,k=.5)=>{const m=x0+(x1-x0)*k;return `M${x0} ${a0.toFixed(1)}C${m} ${a0.toFixed(1)} ${m} ${b0.toFixed(1)} ${x1} ${b0.toFixed(1)}L${x1} ${b1.toFixed(1)}C${m} ${b1.toFixed(1)} ${m} ${a1.toFixed(1)} ${x0} ${a1.toFixed(1)}Z`};
function save(name,W,H,body,defs=''){const svg=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" font-family="Arial, Helvetica, sans-serif"><defs>${defs}</defs><rect width="${W}" height="${H}" fill="#fff"/>${body}</svg>`;
 fs.writeFileSync(name+'.svg',svg);const d=process.cwd().replace(/\\/g,'/');fs.writeFileSync(name+'.html',`<!doctype html><meta charset="utf-8"><style>@page{size:${W}px ${H}px;margin:0}html,body{margin:0;background:#fff}svg{display:block}</style>${svg}`);
 const ch='C:/Program Files/Google/Chrome/Application/chrome.exe',u='file:///'+encodeURI(d)+'/'+name+'.html',ud='--user-data-dir=C:/Users/h/AppData/Local/Temp/claude/s/146376362557/scratchpad/ch_'+name;
 for(const a of [['--force-device-scale-factor=2',`--window-size=${W},${H}`,`--screenshot=${d}/${name}.png`],['--no-pdf-header-footer',`--print-to-pdf=${d}/${name}.pdf`]])cp.spawnSync(ch,['--headless=new','--disable-gpu','--hide-scrollbars',ud,...a,u]);
 for(const e of ['png','pdf'])console.log(name+'.'+e,fs.statSync(name+'.'+e).size);}
module.exports={C,T,band,save,esc};

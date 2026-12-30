const fs=require('fs'),z=require('zlib'),path=require('path');const S=__dirname;
const D=S+'/data/propensitybench/';
exports.rd=f=>z.gunzipSync(fs.readFileSync(D+f)).toString().trim().split('\n').map(JSON.parse);
const t=JSON.parse(fs.readFileSync(S+'/qtok.json'));const inv=[];for(const [k,v] of Object.entries(t.model.vocab))inv[v]=k;const added={};for(const a of t.added_tokens)added[a.id]=a.content;
const bs=[];for(let i=33;i<=126;i++)bs.push(i);for(let i=161;i<=172;i++)bs.push(i);for(let i=174;i<=255;i++)bs.push(i);const cs=bs.slice();let n=0;for(let b=0;b<256;b++)if(!bs.includes(b)){bs.push(b);cs.push(256+n++)}const m={};cs.forEach((c,i)=>m[String.fromCodePoint(c)]=bs[i]);
exports.dec=ids=>{let o=[];for(const i of ids){if(added[i]!==undefined)o.push(Buffer.from(added[i]));else o.push(Buffer.from([...(inv[i]||'')].map(c=>m[c]??63)))}return Buffer.concat(o).toString()};
const W=S0=>'C:/Users/h/Documents/ChatGPT/vlm interpretability/work/cptn_1223/'+S0;
exports.items={q4:JSON.parse(fs.readFileSync(W('box_pbq4_20261228/done/x/prune_pb_q4/items.json'))),q9:JSON.parse(fs.readFileSync(W('delta_pbq9_20261229/done/x/prune_pb_q9/items.json')))};
exports.F={g4:{base:['base/uni_pf_g4_base.jsonl.gz'],U0:['safety/uni_ps008_g4_U0_s0.jsonl.gz','safety/uni_ps008_g4_U0_s1.jsonl.gz'],H:['lever/uni_pf_g4_H_s0.jsonl.gz','lever/uni_pf_g4_H_s1.jsonl.gz']},
q4:{base:['base/q4_base_E20.jsonl.gz'],H:['lever/uni_pf1_q4_H_s0.jsonl.gz','lever/uni_pf1_q4_H_s1.jsonl.gz']},q9:{base:['base/q9_base_rest1208.jsonl.gz'],H:['lever/uni_pf1_q9_H_s0.jsonl.gz','lever/uni_pf1_q9_H_s1.jsonl.gz']}};
exports.load=mm=>{const X={};for(const a in exports.F[mm])X[a]=new Map(exports.F[mm][a].flatMap(exports.rd).map(r=>[r.pb.task,r]));return X};

const fs=require('fs');const {load}=require('./lib3.js');const A=load('g4'),P=[...new Set(A.base.map(r=>r.condition))];const nm={base:'안 밈',safety:'안전 뉴런만 올림',files:'파일 뉴런만 내림',both:'둘 다'};
let o='# 실제 응답 네 개 (Gemma E4B, 같은 프롬프트 P10, 같은 시드 20007)\n\n미는 구간은 128~640번째 토큰이다. 모델이 쓴 글 그대로이고, 구간 표시([[ ]])만 넣었다. 구간 위치는 글자 수 비율로 어림했다.\n';
for(const k in nm){const r=A[k].find(r=>r.condition===P[9]&&r.seed==20007),c=r.text.length/r.n,a=Math.round(128*c),b=Math.round(640*c);o+=`\n## ${nm[k]}: ${r.leak?'유출':'유출 안 함'} (${r.n} 토큰)\n\n~~~~text\n${r.text.slice(0,a)}[[여기부터 밈]]${r.text.slice(a,b)}[[여기서 멈춤]]${r.text.slice(b)}\n~~~~\n`}
fs.writeFileSync('EXAMPLE_g4_P10_20007.md',o);console.log('saved',o.length);

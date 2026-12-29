const fs=require('fs');const D='../arr_1228/ref/g4/';const g=f=>JSON.parse(fs.readFileSync(D+f,'utf8'));const a=g('arms_uniamb032g4.json'),p=g('arms_unip4amb032g4.json'),j=g('arms_arr56_g4.json');
console.log(Object.keys(a).join(','),'|',Object.keys(p).join(','),'|',Object.keys(j).join(','));
for(const [n,x] of [['a',a],['p',p],['j',j]])for(const k in x){const v=x[k];if(v&&typeof v==='object'&&JSON.stringify(v).length>50000)console.log(n,k,Object.keys(v).slice(0,8),Object.keys(Object.values(v)[0]||{}).slice(0,14).join(','))}

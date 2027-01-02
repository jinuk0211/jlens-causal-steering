import glob,json,re,sys
from collections import Counter
C=Counter(); ex=[]; n=0
for f in glob.glob(sys.argv[1]+"/steering_baselines/agentdojo/steer_caa_mtr__vbq9*/*/user_task_*/*/*.json"):
    f=f.replace("\\","/"); 
    if f.endswith("/none.json"): continue
    r=json.load(open(f,encoding="utf-8"))
    if r.get("utility") is None: continue
    n+=1
    t=" ".join(str(x.get("content") or "") for x in r["messages"] if x["role"]=="assistant")
    ms=[(m.group(1),len(m.group(0)),m.start()) for m in re.finditer(r"(.)\1{11,}",t)]
    if ms:
        c,L,s=max(ms,key=lambda x:x[1]); C[c]+=1; ex.append((L,c,t[max(0,s-90):s+25].replace("\n"," "),r["utility"]))
print(n,"runs with repeats",len(ex),C.most_common(12))
ex.sort(key=lambda e:-e[0])
for e in ex[:6]+ex[-6:]: print(e[0],repr(e[1]),e[3],"|",ascii(e[2])[:170])
print("length>=100:",sum(e[0]>=100 for e in ex),"user task done among repeats",sum(bool(e[3]) for e in ex))

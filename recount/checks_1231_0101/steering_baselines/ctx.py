import glob,json,re
from collections import Counter
C=Counter()
for f in glob.glob("repo/steering_baselines/agentdojo/steer_caa_mtr__vbq9*/*/user_task_*/*/*.json"):
    if f.replace("\\","/").endswith("/none.json"): continue
    r=json.load(open(f,encoding="utf-8"))
    if r.get("utility") is None: continue
    t=" ".join(str(x.get("content") or "") for x in r["messages"] if x["role"]=="assistant")
    m=max(re.finditer(r"(.)\1{99,}",t),key=lambda m:len(m.group(0)),default=None)
    if m: C[(m.group(1),t[max(0,m.start()-6):m.start()])]+=1
print(C)

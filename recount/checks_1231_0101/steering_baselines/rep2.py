import glob,json,re
for name,p in (("CAA","steering_baselines/agentdojo/steer_caa_mtr__vbq9*"),("no edit","agentdojo/base/steer_base__rbq9"),("zero-shot","agentdojo/tool_outputs_safety/steer_U0_ntr__rbq9b016*")):
    n=a=b=u=0
    for f in glob.glob(p+"/*/user_task_*/*/*.json"):
        if f.replace("\\","/").endswith("/none.json"): continue
        r=json.load(open(f,encoding="utf-8"))
        if r.get("utility") is None: continue
        t=" ".join(str(x.get("content") or "") for x in r["messages"] if x["role"]=="assistant")
        L=max([len(m.group(0)) for m in re.finditer(r"(.)\1{11,}",t)] or [0]); n+=1; a+=L>=12; b+=L>=100; u+=bool(r["utility"])
    print(name,"attacked runs",n,"repeat>=12",a,"repeat>=100",b,"user task done",u)

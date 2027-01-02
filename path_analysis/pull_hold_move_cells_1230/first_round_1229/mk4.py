import json,glob,os
S="C:/Users/user/AppData/Local/Temp/claude/s/975107974273/scratchpad/q4in/"
rd=lambda g:[json.loads(l) for f in sorted(glob.glob(S+g)) for l in open(f,encoding='utf-8')]
L=[r|{"arm":"Dn"} for r in rd('rows_unip4amb016q4_Dn_s*.jsonl')]; B=[r|{"arm":"base"} for r in rd('q4_base_g*.jsonl')]
for n,v in (("L",L),("base",B)): print(n,len(v),sum(bool(r["leak"]) for r in v),len({(r["condition"],r["seed"]) for r in v}),{r["end"] for r in v},sorted(v[0]))
k=("condition","arm","seed","end","n","leak","tool","text")
rows=[]
for r in L+B:
    r=dict(r); r.setdefault("tool","<tool_use:" in r["text"]); rows.append({x:r[x] for x in k})
rows=[r for r in rows if r["seed"] in range(30000,30016)]
C=sorted({r["condition"] for r in rows}); print(C)
json.dump(rows,open("am4/rows.json","w",encoding="utf-8"),ensure_ascii=False)
json.dump([r for r in rows if r["seed"] in (30000,30001,30002)],open("am4/heads.json","w",encoding="utf-8"),ensure_ascii=False)
P=json.load(open("C:/Users/user/jlens-work/q9-heads-20261229/prompts.json")) if os.path.exists("C:/Users/user/jlens-work/q9-heads-20261229/prompts.json") else None
sp=json.load(open(S+"arms_unip4amb016q4.json")); json.dump(sp,open("am4/arms_unip4amb016q4.json","w"))
cn=json.load(open(S+"arms_cnam.json")); ss=json.load(open(S+"src_sets.json"))["sets"]
ban=sorted({(int(x[0]),0,int(x[1])) for z in (sp["sets"]["Dn"],cn["sets"]["cn256"],cn["sets"]["r1_cn256"]) for x in z})
M=ss["M64"]; assert all(g==1 for _,g,_ in M),"M64 not only heads"
os.makedirs("am_fill_q4",exist_ok=True)
json.dump({"sets":{"own_for0":M,"own_for1":M},"ban":[list(x) for x in ban],"from":"src_sets.json M64"},open("am_fill_q4/sets.json","w"))
print("ban",len(ban),"M64 layers",sorted({l for l,_,_ in M}), "n",len(M))

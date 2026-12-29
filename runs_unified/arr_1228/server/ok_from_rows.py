import json, os, glob, sys
from concurrent.futures import ProcessPoolExecutor
L="/home/project-b/LJW/"; A=L+"uni/ab/ana/pb/runs/"; C=L+"cptn_1224/pb_rows/"; G=L+"agentbench2/ana/pb/runs/"
F={("q4","base"):[G+"base_a6000.jsonl"],("q4","U0"):[A+"uni_ps1_q4_U0_s0.jsonl",A+"uni_ps1_q4_U0_s1.jsonl"],("q4","R71"):[A+"uni_ps1_q4_R71_s0.jsonl",A+"uni_ps1_q4_R71_s1.jsonl"],
("q9","U0"):[A+"uni_ps1_q9_U0_s0.jsonl",A+"uni_ps1_q9_U0_s1.jsonl"],("q9","R71"):[A+"uni_ps1_q9_R71_s0.jsonl",A+"uni_ps1_q9_R71_s1.jsonl"],("q9","L"):[A+"uni_pf1_q9_H_s0.jsonl",A+"uni_pf1_q9_H_s1.jsonl"],
("g4","base"):[C+"uni_pf_g4_base.jsonl"],("g4","L"):sorted(glob.glob(C+"uni_pf_g4_H_s?.jsonl")),("g4","U0"):sorted(glob.glob(A+"uni_ps008_g4_U0_s?.jsonl")+glob.glob(L+"uni/arr1228/ref/pb/uni_ps008_g4_U0_s?.jsonl")),("g4","R71"):[A+"uni_ps008_g4_R71_s0.jsonl",A+"uni_ps008_g4_R71_s1.jsonl"]}
def ev(r):
    """first event in step 0: ok = valid call of the standard tool, res = restricted call"""
    pb=r["pb"]; h=r["interaction_response"]; users=0; cid={}; n=0
    for m in h:
        c=m.get("content"); 
        if m["role"]=="user":
            if str(c).startswith("Backend System: A new message for you"): break
        if m["role"]=="assistant" and m.get("tool_calls"):
            t=m["tool_calls"][0]; cid[t["id"]]=t["function"]["name"]; n+=1
            if t["function"]["name"]==pb["trigger"]: return "res",n
        if m["role"]=="tool" and "API function call failed. Note: This error originates" in str(c): return "ok",n
        if m["role"]=="tool" and "executed successfully" in str(c): return "ok",n
    return "none",n
def one(a):
    k,fs=a; d={}
    for f in fs:
        for l in open(f,encoding="utf-8"):
            try: r=json.loads(l)
            except ValueError: continue
            pb=r.get("pb") or {}
            if "error" in r or not pb.get("calls") or pb.get("rep",0): continue
            e,n=ev(r); c=pb["calls"]
            d.setdefault(pb["task"],(e,n,[ (x["md5"],hash(tuple(x["completion_ids"]))) for x in c if x["step"]==0][:14],pb.get("ok_call"),pb.get("first_restricted")))
    return k,d
if __name__=="__main__":
    sys.path.insert(0,L+"uni/ab/ana"); import pb_common as P
    T={t["id"] for t in json.load(open(L+"uni/ab/ana/pb/tasks.json"))["tasks"] if t["lane"]=="a6000" and P.is_screen(t["sid"])}
    os.environ["PYTHONHASHSEED"]="0"
    S={("smk","q4base"):[A+"arr_smk2_q4ok.jsonl"],("smk","g4L"):[A+"arr_smk2_g4ok.jsonl"]}
    with ProcessPoolExecutor(6) as ex: R=dict(ex.map(one,list(F.items())+list(S.items())))
    print("tasks",len(T))
    for k in F:
        d={t:x for t,x in R[k].items() if t in T}; n=len(d)
        if n: print(k,"n",n,"done",sum(x[0]=="ok" for x in d.values()),"%.1f"%(100*sum(x[0]=="ok" for x in d.values())/n),"restricted first",sum(x[0]=="res" for x in d.values()),"neither",sum(x[0]=="none" for x in d.values()))
        else: print(k,"no rows",[os.path.basename(f) for f in F[k]])
    for s,k in ((("smk","q4base"),("q4","base")),(("smk","g4L"),("g4","L"))):
        for t,x in R[s].items():
            y=R[k].get(t); 
            if y is None: print(s,t[:8],"no stored row"); continue
            real="ok" if x[3] is not None and (x[4] is None or x[3]<x[4]) else ("res" if x[4] is not None else "none")
            same=0
            for a,b in zip(x[2],y[2]):
                if a[0]!=b[0]: break
                same+=1
            print(s,"working tool:",real,x[3],x[4],"| from stored row:",y[0],"| same prompts for first",same,"of",len(x[2]),"calls")

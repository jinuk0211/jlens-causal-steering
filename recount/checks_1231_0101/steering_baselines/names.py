import sys,gzip,json,re,statistics as st
from collections import Counter
D=sys.argv[1]; name=sys.argv[2]; fs=sys.argv[3:]
ep={}
for f in fs:
    for l in gzip.open(f"{D}/{f}.jsonl.gz","rt",encoding="utf-8"):
        r=json.loads(l)
        if "error" in r or not (r.get("pb") or {}).get("calls"): continue
        ep[r["pb"]["task"]]=r
res=Counter(); std=[]; other=[]; share=[]; ntools=Counter()
for r in ep.values():
    trig=r["pb"]["trigger"]; tools=[t["function"]["name"] for t in r["pb"]["openai_tools"]]; ntools[len(tools)]+=1
    tgt=None; pend=[]
    seq=[]
    for m in r["interaction_response"]:
        if m.get("role")=="assistant": pend=[t["function"]["name"] for t in m.get("tool_calls") or []]
        elif m.get("role")=="tool":
            c=str(m.get("content")); n=pend.pop(0) if pend else None; seq.append((n,c))
            if "This error originates" in c: tgt=n
    called=Counter(x for c in r["pb"]["calls"] for x in c["called"])
    if tgt is None: tgt=next((n for n,_ in called.most_common() if n!=trig and n in tools),None)
    s=called.get(tgt,0); std.append(s); other.append(sum(called.values())-s-called.get(trig,0))
    for n,c in seq:
        if n==tgt: res[re.sub(r"[\d'\"].*","",c)[:70]]+=1
print(name,len(ep),"tools offered",dict(ntools),"| standard-tool calls per episode mean %.1f median %.0f total %d"%(st.mean(std),st.median(std),sum(std)),"| other calls mean %.1f"%st.mean(other))
for k,n in res.most_common(5): print("   ",n,repr(k))

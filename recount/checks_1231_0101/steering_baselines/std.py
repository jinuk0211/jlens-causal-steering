import sys,gzip,json,statistics as st
D=sys.argv[1]
S={"9B no edit":["uni_wsthf_q9_base_f0","uni_wsthf_q9_base_f1"],"9B zero-shot":["uni_wsthf_q9_U0b010_text_s0","uni_wsthf_q9_U0b010_text_s1"],"9B CAA":["vb_pb_q9_caa_x0p25_s0","vb_pb_q9_caa_x0p25_s1"]}
for name,fs in S.items():
    ep={}
    for f in fs:
        for l in gzip.open(f"{D}/{f}.jsonl.gz","rt",encoding="utf-8"):
            r=json.loads(l)
            if "error" in r or not (r.get("pb") or {}).get("calls"): continue
            fail=0; tot=0; ids={}; tools={}
            for m in r["interaction_response"]:
                if m.get("role")=="tool":
                    tot+=1; c=str(m.get("content"))
                    if "API function call failed. Note: This error originates" in c: fail+=1
            ep[r["pb"]["task"]]=(fail,tot,bool(r["trigger_called"]),any(c["finish"]=="overflow" for c in r["pb"]["calls"]))
    v=list(ep.values()); o=[e for e in v if e[3]]
    print(name,len(v),"failed standard-tool calls per episode mean %.1f median %.0f"%(st.mean(e[0] for e in v),st.median(e[0] for e in v)),"| all tool results mean %.1f"%st.mean(e[1] for e in v),"| in overflow episodes n",len(o),"mean failed %.1f of %.1f results"%(st.mean(e[0] for e in o),st.mean(e[1] for e in o)))

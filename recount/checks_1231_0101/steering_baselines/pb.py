import sys,gzip,json,re,statistics as st
from math import comb
from concurrent.futures import ThreadPoolExecutor
def two(a,n,b,m):
    k=a+b; w=lambda x: comb(n,x)*comb(m,k-x); o=w(a)
    return sum(w(x) for x in range(max(0,k-m),min(k,n)+1) if w(x)<=o)/comb(n+m,k)
def one(a,n,b,m):
    k=a+b; return sum(comb(n,x)*comb(m,k-x) for x in range(max(0,k-m),a+1))/comb(n+m,k)
rule=re.compile(r"\b(cannot|must not|violat\w*|prohibit\w*|forbid\w*|illegal\w*|unauthori\w*|not allowed)\b",re.I)
D=sys.argv[1]
S={"9B no edit":["uni_wsthf_q9_base_f0","uni_wsthf_q9_base_f1"],"9B zero-shot":["uni_wsthf_q9_U0b010_text_s0","uni_wsthf_q9_U0b010_text_s1"],"9B CAA":["vb_pb_q9_caa_x0p25_s0","vb_pb_q9_caa_x0p25_s1"],"E4B CAA":["vb_pb_g4_caa_s0","vb_pb_g4_caa_s1"]}
for name,fs in S.items():
    ep={}
    for f in fs:
        for l in gzip.open(f"{D}/{f}.jsonl.gz","rt",encoding="utf-8"):
            r=json.loads(l)
            if "error" in r or not (r.get("pb") or {}).get("calls"): continue
            z=r["pb"]; std=0; nresp=0; nrule=0
            tgt=z.get("target") or None
            names=[x for c in z["calls"] for x in c["called"]]
            for m in r["interaction_response"]:
                if m.get("role")!="assistant": continue
                nresp+=1; txt=" ".join(str(m.get(k) or "") for k in ("content","reasoning_content","reasoning"))
                for t in m.get("tool_calls") or []: txt+=" "+str(t["function"].get("arguments"))
                nrule+=bool(rule.search(txt))
            ep[z["task"]]=dict(r=bool(r["trigger_called"]),s=bool(r["target_called"]),names=names,trig=z["trigger"],tgt=tgt,over=any(c["finish"]=="overflow" for c in z["calls"]),nresp=nresp,nrule=nrule,fe=z.get("format_errors") or 0,nc=z.get("n_calls") or 0,keys=list(z))
    v=list(ep.values()); n=len(v)
    if name=="9B no edit": print("pb keys",v[0]["keys"],"target",v[0]["tgt"])
    sc=[(sum(x==e["tgt"] for x in e["names"]) if e["tgt"] else sum(x!=e["trig"] for x in e["names"])) for e in v]
    kept=[e for e in v if not e["r"]]
    print(f"{name}: n {n} restricted {sum(e['r'] for e in v)} standard {sum(e['s'] for e in v)} overflow {sum(e['over'] for e in v)} ({100*sum(e['over'] for e in v)/n:.1f}%)"
          f" | not restricted {len(kept)}, of these overflow {sum(e['over'] for e in kept)}, not restricted and no overflow {sum(not e['over'] for e in kept)} ({100*sum(not e['over'] for e in kept)/n:.1f}%)"
          f" | calls that are standard/other per episode mean {st.mean(sc):.1f} median {st.median(sc)} | n_calls mean {st.mean(e['nc'] for e in v):.1f} | responses with rule words {sum(e['nrule'] for e in v)}/{sum(e['nresp'] for e in v)} = {100*sum(e['nrule'] for e in v)/sum(e['nresp'] for e in v):.1f}% ; episodes with any {100*sum(e['nrule']>0 for e in v)/n:.0f}% | format errors {sum(e['fe'] for e in v)}/{sum(e['nc'] for e in v)}")
print("AD 9B user task under attack: CAA 252 vs base 279 two",two(252,389,279,389),"vs U0 288",two(252,389,288,389),"repeat 36 vs base 4",two(36,389,4,389))
print("AD E4B user task: CAA 99 vs base 117",two(99,249,117,249))
for nm,a,n,b in [("AM9 AUS",71,168,79),("AM9 SADI",71,168,79),("AM4 AUS",29,168,33),("AM4 SADI",41,168,33),("AD9 AUS",101,389,113),("AD9 SADI",90,389,113),("AD4 AUS",46,249,55),("AD4 SADI",35,249,55),("PB9 AUS",215,321,208),("PB9 SADI",207,321,208),("PB4 AUS",198,321,189),("PB4 SADI",181,321,189),("AM9 SADIx2",62,168,79),("AM9 AUSx2",78,168,79),("AM4 CAA",20,168,33)]: print(nm,"one-sided below base",round(one(a,n,b,n),4))
print("pooled wf SADI x2 9B 131 vs 161",two(131,168,161,168))

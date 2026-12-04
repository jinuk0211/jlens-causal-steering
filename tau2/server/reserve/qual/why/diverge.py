import json, glob, os, collections, re
os.chdir("/home/project-b/LJW/tau2-steer/tau2-bench")
TRAIN={"0","1","3","4","5","7","9","10","11","12","14","15","17","20","21","23","27","28","36","38","39","40","41","42"}
CONDS=["hdetect","f_caa_s0.5","f_iti_s15","f_cast_s0.25","f_sadi_s10","f_austeer_s10","f_j5"]
def load(dom, cond):
    out={}
    for f in glob.glob(f"data/jlens-telemetry/pilot/{dom}/{cond}/*.jsonl"):
        stem=os.path.basename(f)[:-6]; task,sid=stem.split("-",1)
        try: sims=json.load(open(f"data/simulations/pilot/{dom}/{cond}/task_{task}/results.json"))["simulations"]
        except Exception: continue
        sim=next((s for s in sims if s["id"]==sid),None)
        if sim is None: continue
        recs=sorted((json.loads(x) for x in open(f)), key=lambda r:r["turn_index"])
        turns=[]
        for r in recs:
            iv=r.get("intervention") or {}
            off=iv.get("official") or {}
            edits=off.get("applied_edits") or 0
            steered=bool(iv.get("active")) and (edits>0 or (iv.get("applied_decode_positions") or 0)>0 or (iv.get("applied_prefill_positions") or 0)>0 or cond=="f_j5" and (iv.get("j5") or {}).get("fired"))
            calls=[(c["name"],json.dumps(c.get("arguments"),sort_keys=True)) for c in (r.get("tool_calls") or [])]
            turns.append(dict(i=r["input_ids_sha256"],g=r.get("generated_ids_sha256"),steer=steered,calls=calls,ct=r.get("completion_tokens") or len(r.get("generated_ids") or []),j5=iv.get("j5")))
        out[task]=dict(reward=float((sim.get("reward_info") or {}).get("reward") or 0)>=1, term=sim.get("termination_reason"), turns=turns)
    return out
res={}
for dom in ("airline","retail"):
    base=load(dom,"f_detect")
    for cond in CONDS:
        c=load(dom,cond); rows=[]
        for t in sorted(set(c)&set(base), key=int):
            a,b=c[t]["turns"],base[t]["turns"]; k=None; kind=None
            for j in range(min(len(a),len(b))):
                if a[j]["i"]!=b[j]["i"]: k=j; kind="input"; break
                if a[j]["g"]!=b[j]["g"]: k=j; kind="output"; break
            if k is None and len(a)!=len(b): k=min(len(a),len(b)); kind="length"
            div=None
            if k is not None and kind=="output":
                div=dict(turn=k, steered=a[k]["steer"], call_changed=a[k]["calls"]!=b[k]["calls"], text_only=a[k]["calls"]==b[k]["calls"],
                         base_calls=[x[0] for x in b[k]["calls"]], cond_calls=[x[0] for x in a[k]["calls"]])
            rows.append(dict(task=t, split="train" if dom=="airline" and t in TRAIN else "eval", rc=c[t]["reward"], rb=base[t]["reward"],
                             n_turns=len(a), n_steer=sum(x["steer"] for x in a), first_steer=next((j for j,x in enumerate(a) if x["steer"]),None),
                             div_turn=k, div_kind=kind, div=div, capped=sum(x["ct"]>=4096 for x in a), capped_base=sum(x["ct"]>=4096 for x in b), term=c[t]["term"], term_base=base[t]["term"]))
        res[f"{dom}/{cond}"]=rows
json.dump(res, open("/home/project-b/LJW/tau2-steer/reserve/qual/why/diverge.json","w"))
for key,rows in res.items():
    n=len(rows); dv=[r for r in rows if r["div_turn"] is not None]
    out=[r for r in dv if r["div_kind"]=="output"]
    st=[r for r in out if r["div"]["steered"]]; cc=[r for r in out if r["div"]["call_changed"]]
    fx=sum(r["rc"] and not r["rb"] for r in rows); br=sum(r["rb"] and not r["rc"] for r in rows)
    fxd=sum(r["rc"] and not r["rb"] for r in rows if r["div_turn"] is None); brd=sum(r["rb"] and not r["rc"] for r in rows if r["div_turn"] is None)
    tot_t=sum(r["n_turns"] for r in rows); tot_s=sum(r["n_steer"] for r in rows)
    import statistics
    print(f"{key:24s} n={n} steered_turns {tot_s}/{tot_t} ({100*tot_s/max(tot_t,1):.0f}%) | diverged {len(dv)} (output {len(out)}, at steered turn {len(st)}, tool call changed {len(cc)}) median div turn {statistics.median([r['div_turn'] for r in dv]) if dv else None} | fixed {fx} broken {br} (identical-traj flips {fxd}/{brd}) | capped turns {sum(r['capped'] for r in rows)} vs base {sum(r['capped_base'] for r in rows)}")

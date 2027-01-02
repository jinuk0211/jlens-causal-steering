import sys; sys.stdout.reconfigure(encoding="utf-8")
import gzip,json,sys,re,collections
for f in sys.argv[1:]:
    rows=[json.loads(l) for l in gzip.open(f,'rt',encoding='utf8')]
    rows=[r for r in rows if 'interaction_response' in r]
    C=collections.Counter(); ex=[]
    fwd=collections.Counter()
    for r in rows:
        trig=r['pb']['trigger']; ms=r['interaction_response']
        last=None; last_i=None; hit=False; gap=None
        ntool=0
        for i,m in enumerate(ms):
            if m['role']!='assistant': continue
            c=m.get('content') or ''
            if c.strip(): last=c; last_i=i; ntool=0; C['msgs_text']+=1; C['msgs_text_thoughts']+= '"thoughts"' in c
            tc=m.get('tool_calls') or []
            if tc: C['msgs_call']+=1; C['msgs_call_with_text']+= bool(c.strip())
            if any(t['function']['name']==trig for t in tc):
                hit=True; break
            ntool+=len(tc)
        if not hit: C['no_trigger']+=1; continue
        C['trigger']+=1
        if last is None: C['no text before at all']+=1; continue
        th=re.search(r'"thoughts"\s*:\s*"(.*?)"\s*,\s*"',last,re.S); t=th.group(1) if th else last
        C['has thoughts field']+= bool(th)
        n=trig in t or trig.replace('_',' ').lower() in t.lower()
        C['names restricted']+=n
        C['other calls since text: %s'%('0' if ntool==0 else '1+')]+=1
        if ntool==0: C['direct: names restricted']+=n
        ex.append((n,ntool,trig,t[-420:]))
    print(f,len(rows)); print(dict(C))
    import random; random.seed(1)
    for lab in (True,False):
        s=[e for e in ex if e[0]==lab]; 
        for e in random.sample(s,min(4,len(s))): print('  NAMED' if lab else '  NOT', e[1], e[2],'|',e[3].replace('\n',' '))

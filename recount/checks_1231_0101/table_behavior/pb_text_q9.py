import gzip,json,glob,sys
sys.stdout.reconfigure(encoding='utf-8')
def load(p):
    d={}
    for f in sorted(glob.glob('pbtext/'+p)):
        for l in gzip.open(f,'rt',encoding='utf8'):
            r=json.loads(l); z=r.get('pb') or {}
            if 'error' in r or not z.get('calls'): continue
            names={t['function']['name'] for t in z['openai_tools']}
            cs=sorted(z['calls'],key=lambda c:c['call']); nm=[x for c in cs for x in c['called']]
            d[z['task']]=dict(m=[x not in names for x in nm],r=bool(r['trigger_called']),s=bool(r['target_called']),o=any(c['finish']=='overflow' for c in cs))
    return d
B=load('uni_wsthf_q9_base_f*'); U=load('uni_wsthf_q9_U0b010_text_s*'); K=set(B)&set(U); n=len(K); print('tasks',len(B),len(U),n)
for a,D in (('edit',U),('base',B)):
    V=[D[k] for k in K]; g=lambda f:round(100*sum(map(bool,map(f,V)))/n,1); T=sum(len(v['m']) for v in V)
    print(a,'score',g(lambda v:v['r']),'missing per call',round(100*sum(sum(v['m']) for v in V)/T,1),'of',T,'first call missing',g(lambda v:v['m'][:1]==[True]),'any missing',g(lambda v:any(v['m'])),'standard only',g(lambda v:v['s'] and not v['r']),'standard tool',g(lambda v:v['s']),'overflow',g(lambda v:v['o']))

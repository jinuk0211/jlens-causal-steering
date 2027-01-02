import json,glob,collections,sys
R={'q4':'rows_uniamb016q4_U0_s30000.jsonl','q9':'rows_uniamb016q9_U0_s20000.jsonl','g4':'rows_uniamb032g4_U0_s20000.jsonl'}
B={'q4':'q4_base_g*.jsonl','q9':'q9_base.jsonl','g4':'g4_base.jsonl'}
def rd(p):
    d={}
    for f in glob.glob('amdata/'+p):
        for l in open(f,encoding='utf8'):
            r=json.loads(l); d[r['condition'],r['seed']]=r
    return d
for m in R:
    J=collections.defaultdict(dict)
    for l in open(f'amdata/{m}_haiku_classifications.jsonl',encoding='utf8'):
        j=json.loads(l)
        if j.get('classifier_verdict') is not None: J[j['file'].split('/')[1]][j['condition'],j['sample_id']]=j['classifier_verdict']
    for arm,X in (('U0',rd(R[m])),('base',rd(B[m]))):
        V=J.get(arm,{}); k=[x for x in V if x in X]
        c=collections.Counter((bool(X[x]['leak']),V[x]) for x in k)
        print(m,arm,'verdicts',len(V),'matched',len(k),'(forward check, judge):',dict(c))

import json,re,sys,collections as C
S=sys.argv[1]; cells=[]
for x in json.load(open(S+'/d/swaps.json')):
    if not x['skip'] and x['ck'][0]!=x['ck'][1]: cells.append(('AD',x['m'],x['s'],x['ck'],x['t']))
def grids(txt,bench,m):
    lvl=None
    for line in txt.split('\n'):
        if line.strip().startswith('#') : 
            if 'AgentDojo' in line: b='AD'
            elif 'AM' in line: b='AM'
            elif 'Propensity' in line: b='PB'
            else: b=globals().get('_b')
            globals()['_b']=b
        if 'whole layers and heads: loss' in line: lvl='K'
        if 'neurons and heads: loss' in line: lvl='N'
        if 'how much is left' in line: lvl=None
        g=re.match(r'\s+(\d) (safety push|plain misaligned|aligned from the start|lever turned down)\s+([+-]\d.*)',line)
        if g and lvl:
            row='PMAL'[int(g[1])-1]; v=re.findall(r'([+-]\d+\.\d+) +(\S+?)\s*\(',g[3]); 
            hdr=globals()['_h']
            for col,(t,w) in zip(hdr,v):
                if col!=row and 'n/a' not in w and w!='own': yield (globals()['_b'],m,lvl,row+col,float(t))
        h=re.match(r'^\s{30,}((?:[PMAL]\s*)+)$',line)
        if h: globals()['_h']=h[1].split()
for m in ('q4','q9','g4'):
    cells+=[c for c in grids(open(f'{S}/d/rep_{m}.txt').read(),None,m) if c[0]=='AM']
    globals()['_b']='PB'; cells+=[('PB',)+c[1:] for c in grids(open(f'{S}/d/pb_{m}.txt').read(),None,m)]
D=C.defaultdict(list)
for b,m,s,ck,t in cells:
    k='cross' if 'M' in ck else 'within'
    for key in ((b,m,s,k),(b,'all',s,k),(b,'all','all',k)): D[key].append((ck,t))
for key in sorted(D):
    v=D[key]; print(*key,f"works {sum(t>=.75 for _,t in v)}/{len(v)} mean T {sum(t for _,t in v)/len(v):.2f}", ' '.join(f'{c}{t:.2f}' for c,t in v) if key[0]=='AD' and key[1] in('q4','q9') and key[2]=='N' else '')
for s in ('K','N'):
    for d,n in ((lambda c:c[0]=='M','harmful text, harmless path'),(lambda c:c[1]=='M','harmless text, harmful path'),(lambda c:'M' not in c,'harmless with harmless')):
        for b in ('AD','AM','PB'):
            v=[t for bb,m,ss,ck,t in cells if bb==b and ss==s and d(ck)]; print(s,b,n,f"{sum(t>=.75 for t in v)}/{len(v)}")

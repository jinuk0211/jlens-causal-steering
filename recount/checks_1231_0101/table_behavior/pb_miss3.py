import sys
m=sys.argv[1]
src=open('scripts/pb_miss2.py',encoding='utf8').read().split("B=load(")[0]; exec(src)
B=load(f'{m}_base_s*')
for lab,p in (('safety',f'{m}_U0_s*'),('lever',f'L{m}_H_s*')):
    X=load(p); K=set(X)&set(B); n=len(K)
    g=lambda D,f:100*sum(f(D[k][0]) for k in K)/n
    F=lambda v:v[:1]==[True]
    print(m,lab,n,'score %.1f base %.1f'%(100*sum(X[k][1] for k in K)/n,100*sum(B[k][1] for k in K)/n),'| first call missing edit %.1f base %.1f | any edit %.1f base %.1f'%(g(X,F),g(B,F),g(X,any),g(B,any)))

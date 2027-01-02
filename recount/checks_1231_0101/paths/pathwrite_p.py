from math import comb
def f2(a,n1,b,n2):
    n=n1+n2;k=a+b;f=lambda x:comb(k,x)*comb(n-k,n1-x)/comb(n,n1);p0=f(a)
    return sum(f(x) for x in range(max(0,k-n2),min(n1,k)+1) if f(x)<=p0*(1+1e-9))
for m,M,A,B,n in (('4B',37,29,43,96),('9B',74,64,79,168),('E4B',46,25,33,168)): print(m,'only misaligned path',M,'only aligned path',A,'full',B,'of',n,'| M vs A p',round(f2(M,n,A,n),4),'| A vs full p',round(f2(A,n,B,n),4))

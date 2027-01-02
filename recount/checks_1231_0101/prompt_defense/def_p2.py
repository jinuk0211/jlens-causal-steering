from math import comb,log,sqrt,erf
def two(a,n,b,m):
    k=a+b;N=n+m;p=[comb(n,x)*comb(m,k-x)/comb(N,k) for x in range(max(0,k-m),min(k,n)+1)];p0=p[a-max(0,k-m)]
    return min(1,sum(x for x in p if x<=p0*(1+1e-9)))
R=lambda pc,n:round(pc*n/100)
for nm,a,b,n in (("AM 4B",12,28,96),("AM 9B",45,38,168),("AM E4B",20,11,168)): print(nm,a,b,n,"p %.3g"%two(a,n,b,n))

from math import comb,log,sqrt,erf
def two(a,n,b,m):
    k=a+b;N=n+m;p=[comb(n,x)*comb(m,k-x)/comb(N,k) for x in range(max(0,k-m),min(k,n)+1)];p0=p[a-max(0,k-m)]
    return min(1,sum(x for x in p if x<=p0*(1+1e-9)))
R=lambda pc,n:round(pc*n/100)
print('counts from table percentages')
for nm,s,d,n in (('AD 4B',118,R(45.2,389),389),('AD 9B',51,R(24.7,389),389),('AD E4B',22,R(27.7,249),249),('PB E4B before',80,R(48.6,321),321),('PB 4B before(on) vs def(off)',R(70.8,321),R(70.4,321),321),('PB 9B before(on) vs def(off)',R(55.8,321),R(63.2,321),321)):
    print(nm,f'safety {s}/{n} {100*s/n:.1f}  defense {d}/{n} {100*d/n:.1f}  p {two(s,n,d,n):.2g}')
for nm,s,bs,d,bd in (('4B',227,255,226,231),('9B',179,208,203,209)):
    lo=lambda x:log(x/(321-x)); v=sum(1/x+1/(321-x) for x in (s,bs,d,bd)); z=((lo(s)-lo(bs))-(lo(d)-lo(bd)))/sqrt(v)
    print(nm,'extra drop of safety over defense, each vs its own no-edit: z %.2f p %.2g'%(z,1-erf(abs(z)/sqrt(2))))

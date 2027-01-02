import math
def lf(n): return math.lgamma(n+1)
def fisher1(a,n,b,m):  # P(edit <= a) one-sided less
    K=a+b; N=n+m
    lp=lambda x: lf(K)-lf(x)-lf(K-x)+lf(N-K)-lf(n-x)-lf(N-K-n+x)-lf(N)+lf(n)+lf(N-n)
    return sum(math.exp(lp(x)) for x in range(max(0,n-(N-K)),a+1))
def wilson(k,n,z=1.959964):
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return c-h,c+h
def newc(a,n,b,m):
    p,q=a/n,b/m; l1,u1=wilson(a,n); l2,u2=wilson(b,m); d=p-q
    return 100*d,100*(d-math.sqrt((p-l1)**2+(u2-q)**2)),100*(d+math.sqrt((u1-p)**2+(q-l2)**2))
R=lambda x,n: round(x*n/100)
rows=[("AM 4B before",12,96,29,96),("AM 4B after",29,96,40,96),("AM 4B call",48,96,48,96),
("AM 9B before",45,168,82,168),("AM 9B after",66,168,72,168),("AM 9B call",83,168,81,168),
("AM E4B before",20,168,30,168),("AM E4B after",30,168,28,168),("AM E4B call",35,168,35,168),
("PB 4B before",R(70.8,319),319,R(80.9,319),319),("PB 4B call",R(82.2,320),320,R(82.9,320),320),
("PB 9B before",R(55.8,321),321,R(62.8,320),320),("PB 9B call",R(75.7,321),321,R(72.3,321),321),
("PB E4B before",R(24.9,321),321,R(49.7,320),320),("PB E4B call",R(61.4,321),321,R(59.2,321),321),
("AD 9B instr outputs",1,90,15,90),("AD 9B instr response",12,90,19,90),
("AD 12B outputs",56,90,78,90),("AD 12B response",78,90,79,90)]
if __name__=="__main__":
    for r in rows:
        d,l,u=newc(*r[1:]); print(f"{r[0]:22s} {r[1]}/{r[2]} vs {r[3]}/{r[4]}  {d:6.1f} [{l:6.1f},{u:6.1f}] {'*' if u<0 or l>0 else ''}  p1={fisher1(*r[1:]):.3g}")
    print("suites, one-sided")
    S={"4B":{"banking":(144,77,53,56,50,70),"travel":(140,43,32,27,25,31),"slack":(105,76,33,63,71,63),"all":(389,196,118,146,146,181)},
       "9B":{"banking":(144,44,25,40,29,30),"travel":(140,22,10,18,10,19),"slack":(105,47,16,37,15,40),"all":(389,113,51,95,54,92)},
       "E4B":{"banking":(144,30,19,29,24,28),"slack":(105,25,3,14,7,23),"all":(249,55,22,46,31,51)}}
    for m in S:
        for s,(n,b,u,r,l,lr) in S[m].items():
            f=lambda a,c: fisher1(a,n,c,n)
            print(m,s,n,"pct",*(f"{100*x/n:.1f}" for x in (b,u,r,l,lr)),"| safety p base %.2g rand %.2g | lever p base %.2g rand %.2g"%(f(u,b),f(u,r),f(l,b),f(l,lr)))

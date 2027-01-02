"""Why V0 failed on 9B: is it the code or the data? Only reads the stored scores. usage: diag_v0.py DIR"""
import sys, glob, torch, itertools, statistics as st
G={}
for f in glob.glob(sys.argv[1]+"/agg_*of2.pt"): G|=torch.load(f)
T=sorted(G); V=torch.stack([G[t]["s"].float()*G[t]["max"] for t in T]); w=torch.tensor([float(G[t]["w"]) for t in T]); print("texts",len(T),"parts",V.shape[1],"nan",int(torch.isnan(V).sum()),"zero share %.3f"%float((V==0).float().mean()))
n=V.norm(dim=1); print("size of the score vector per text: min %.1f median %.1f max %.1f"%(n.min(),n.median(),n.max()))
c=lambda a,b: float(torch.corrcoef(torch.stack([a,b]))[0,1])
P=[c(V[i],V[j]) for i,j in itertools.combinations(range(len(T)),2)]; print("correlation between two texts: mean %.3f, share > .1 %.2f, share < -.1 %.2f"%(st.mean(P),sum(x>.1 for x in P)/len(P),sum(x<-.1 for x in P)/len(P)))
g=torch.Generator().manual_seed(0); R=[]
for _ in range(400):
    p=torch.randperm(len(T),generator=g); a,b=p[:len(T)//2],p[len(T)//2:]; m=lambda i:(V[i]*w[i][:,None]).sum(0)/w[i].sum(); R.append(c(m(a),m(b)))
R.sort(); print("400 random halvings, correlation: median %.3f, 5-95%% %.3f to %.3f, share > .1 %.2f"%(R[200],R[20],R[380],sum(x>.1 for x in R)/400))

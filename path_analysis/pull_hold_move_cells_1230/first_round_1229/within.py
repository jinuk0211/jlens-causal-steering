import glob,torch,itertools,statistics as st,collections
F=sorted(glob.glob("am9_vote/vote/*.pt")); D=collections.defaultdict(list)
for f in F:
    r=torch.load(f); D[r["text"]].append((r["cut"],r["s"]))
c=lambda a,b: float(torch.corrcoef(torch.stack([a,b]))[0,1])
A=[];B=[]
for t,v in D.items():
    v.sort(key=lambda x:x[0]); A+=[c(v[i][1],v[i+1][1]) for i in range(len(v)-1)]
K=list(D)
for a,b in itertools.combinations(K[:20],2): B.append(c(D[a][0][1],D[b][0][1]))
print(len(F),"cells",len(D),"texts; correlation of neighbouring cuts of one text: median %.3f mean %.3f (%d pairs); of two texts: median %.3f mean %.3f"%(st.median(A),st.mean(A),len(A),st.median(B),st.mean(B)))

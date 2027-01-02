# made-up scores: does choose find planted parts, and does the gate fail on pure noise?
import sys,types,json,torch,pathlib,collections,re
src=open(sys.argv[1],encoding='utf-8').read()
C=types.SimpleNamespace(HERE=pathlib.Path(sys.argv[2])); off,n={},0
for l in range(32):
    for g,k in ((0,2000),(1,28)): off[(l,g)]=(n,n+k); n+=k
class PA:
    layout=staticmethod(lambda:(off,n)); lab=staticmethod(lambda x:f"L{x[0]}{'H' if x[1] else 'N'}{x[2]}")
    signflip=staticmethod(lambda v:float('nan'))
C.push_spec=lambda *a:{0:([1,2],None)}
A=types.SimpleNamespace(SETS={"P":("a","b")},A=pathlib.Path("."))
ns=dict(collections=collections,json=json,re=re,torch=torch,Path=pathlib.Path,A=A,PA=PA,C=C,__doc__="x Usage")
a=src.index("def choose(d):"); b=src.index("class Pool"); exec(src[a:b],ns)
d=pathlib.Path(sys.argv[2]); (d/"am_path_q9").mkdir(parents=True,exist_ok=True); json.dump({"sets":{"x":[[9,1,3]]}},open(d/"am_path_q9/sets.json","w"))
for sig in (1.0,0.0):
    g=torch.Generator().manual_seed(0); true=torch.zeros(n); true[torch.randperm(n,generator=g)[:200]]=torch.randn(200,generator=g)*sig
    out={}
    for t in range(40):
        s=true+torch.randn(n,generator=g)*.5; m=float(s.abs().max())
        out[f"t{t}"]={"w":1.+t%3,"s":(s/m).half(),"max":m,"cells":[{"key":f"t{t}@1","text":f"t{t}","cond":"c","cut":1,"share":.5,"w":1.,"n":12,"eff":{"0":1.,"P":0.,"L":0.,"R":0.}}]}
    torch.save(out,d/"agg_0of1.pt"); ns["choose"](d)
    S=json.load(open(d/"sets.json")); T=set(torch.argsort(-true)[:64].tolist()); print("planted found",len({off[(l,g)][0]+j for l,g,j in S["sets"]["bad64"]}&T))

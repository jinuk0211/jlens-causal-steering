import os, sys, json
import numpy as np
os.environ["VB_GROUP"]="vec"
sys.path.insert(0,"/home/project-b/LJW/uni/vecbase/srv")
import vb_core as V, vb_paper as Q
Z="/home/project-b/LJW/uni/vecbase/"
D="/home/project-b/LJW/uni/ab/r1203/ana/"
for m,d in (("q4","neq4"),("q9","neq9"),("g4","neg4")):
    cap=dict(np.load(Z+f"cap/am_{m}.npz")); at={int(l):i for i,l in enumerate(cap["layers"])}
    z=json.load(open(D+f"{d}/steer_am/arms_vbam_{m}_vec_f0.json"))["dirs"]
    W=Q.Weights(m); add,step=Q.sizes(Q.safety_edit("am",m,"0"),W)
    L=sorted(add); nl=np.array([cap["norm_0"][at[l]] for l in L])
    out={}
    for name,v in (("safety edit",{l:np.asarray(add[l],float) for l in L}),("CAA",{l:np.array(z["caa"][str(l)]["vec"]) for l in L}),("refusal",{l:np.array(z["rd"][str(l)]["vec"]) for l in L})):
        M=np.stack([v[l] for l in L]); n=np.linalg.norm(M,axis=1); U=M/n[:,None]
        s=np.linalg.norm(M.sum(0))
        adj=np.mean([U[i]@U[i+1] for i in range(len(L)-1)])
        print(m,f"{name:12s} layers {L[0]}-{L[-1]} n={len(L)}  neighbour cosine {adj:.2f}  size of the sum / text activation at the last edited layer {s/nl[-1]:.2f}  (one layer, median {np.median(n/nl):.3f})")

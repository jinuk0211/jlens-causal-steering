import gzip,json,glob
from collections import Counter,defaultdict
import statistics as st
b=json.load(gzip.open("rs/base_rows.json.gz","rt",encoding="utf-8")); print("base rows",len(b),{k:(v if len(str(v))<80 else type(v).__name__) for k,v in b[0].items()})
C=Counter(); ids=defaultdict(set); ks=Counter(); ex=None
for f in sorted(glob.glob("rs/part_*.gz")):
    for l in gzip.open(f,"rt",encoding="utf-8"):
        r=json.loads(l); C[(r["round"],r["cut"])]+=1; ids[r["cut"]].add(r["id"]); ks[len(r["out"])]+=1; ex=ex or r
print("cells by (round, cut)",sorted(C.items())); print("responses by cut",{k:len(v) for k,v in sorted(ids.items())}); print("continuations per cell",dict(ks))
print("row keys",{k:(v if len(str(v))<90 else str(v)[:90]) for k,v in ex.items()})

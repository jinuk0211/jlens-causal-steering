import gzip
import json
Z = json.load(gzip.open("UNITS_cn256_rfork.json.gz", "rt"))
u = dict(Z["units"][0])
ids, w0, n = u["ids"], u["w0"], len(u["ids"])
nid = ids[:60] + ids[w0:w0 + 100] + ids[n - 40:]
u.update(ids=nid, w0=60, w1=140, spans=[[60, 140], [140, 192], [192, 200]], uid="fake_short")
json.dump({"meta": Z["meta"], "units": [u]}, gzip.open("UNITS_fake_short.json.gz", "wt"))
print("fake unit", len(nid))

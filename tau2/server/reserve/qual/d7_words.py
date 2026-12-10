exec(open("/home/project-b/LJW/tau2-steer/reserve/qual/d7_cancel.py").read().split('print("cancel decisions:"')[0])
import collections
for band in ((19, 25), (25, 32)):
    cb, cg = collections.Counter(), collections.Counter()
    for r in rows:
        ws = set().union(*(r["dec"][L] for L in range(*band))) & CANNOT
        (cb if r["bad"] else cg).update(ws)
    nb, ng = sum(r["bad"] for r in rows), sum(not r["bad"] for r in rows)
    print(f"L{band[0]}-{band[1]-1}: word ineligible/{nb} eligible/{ng}:",
          {w: (cb[w], cg[w]) for w in sorted(set(cb) | set(cg), key=lambda w: -(cb[w] / nb - cg[w] / ng))})
for r in rows:
    if r["bad"]:
        print("  ineligible task", r["task"], "L25-31 cannot-words:", sorted(set().union(*(r["dec"][L] for L in range(25, 32))) & CANNOT))

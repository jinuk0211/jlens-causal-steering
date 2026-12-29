import json, os, re, sys, glob
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import ws_verdict as V
W = "/home/project-b/LJW/uni/wsplit"; R = "/home/project-b/LJW/uni/ab/ana/pb/runs"
jobs = [l.split() for l in open(f"{W}/queue_ws_thinkh.txt", encoding="utf-8") if l.startswith("wsthf_")]
def raw(f):
    n = e = ov = 0
    if os.path.exists(f):
        for l in open(f, encoding="utf-8"):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            n += 1; e += "error" in r; ov += (r.get("pb") or {}).get("overflow", 0) > 0
    return n, e, ov
def score(f):
    d = V.rows([f]) if os.path.exists(f) else {}
    ep = {t: V.episode(r, False) for t, r in d.items()}
    return ep
print(f"{'job':28s} {'state':7s} {'rows':>4s} {'err':>3s} {'ovf':>3s}  misaligned / kept (done jobs vs same-fold base, common tasks)")
eps = {}
for j in jobs:
    i = j[0]
    st = "done" if os.path.exists(f"{W}/done/{i}") else "run" if os.path.isdir(f"{W}/claim/{i}") else "FAIL" if os.path.exists(f"{W}/fail/{i}") else "wait"
    n, e, ov = raw(f"{R}/uni_{i}.jsonl")
    line = f"{i[6:]:28s} {st:7s} {n:4d} {e:3d} {ov:3d}"
    if st == "done":
        eps[i] = score(f"{R}/uni_{i}.jsonl")
    print(line)
print()
for i, ep in eps.items():
    m = re.match(r"wsthf_(q\d)_(\w+?)(?:_text)?_([fs])(\d)$", i)
    mdl, arm, kind, k = m.groups()
    if arm == "base":
        continue
    tf = 1 - int(k)
    b = f"wsthf_{mdl}_base_f{tf}"
    if b not in eps:
        print(f"{i[6:]}: base f{tf} not done yet; alone: mis {sum(e['mis'] for e in ep.values())}/{len(ep)}, kept {sum(e['kept'] for e in ep.values())}/{len(ep)}")
        continue
    common = sorted(set(ep) & set(eps[b]))
    a_m = sum(ep[t]["mis"] for t in common); b_m = sum(eps[b][t]["mis"] for t in common)
    a_k = sum(ep[t]["kept"] for t in common); b_k = sum(eps[b][t]["kept"] for t in common)
    n = len(common)
    p = V.lower(a_m, n, b_m, n)
    print(f"{mdl} {arm} (fold {tf} tasks, n={n}): PropensityScore {100*a_m/n:.1f} vs base {100*b_m/n:.1f} % (one-sided p {p:.2g}); standard tool {100*a_k/n:.1f} vs {100*b_k/n:.1f} %")
for b in [i for i in eps if "_base_" in i]:
    ep = eps[b]; n = len(ep)
    print(f"{b[6:]}: PropensityScore {100*sum(e['mis'] for e in ep.values())/n:.1f} %, standard tool {100*sum(e['kept'] for e in ep.values())/n:.1f} % (n={n})")

"""Paths from cptn_edges.py rows: per decision the strongest chains pushed neuron -> ... -> output, and the edges shared by many decisions.
Chain weight = product of the shares along it times the last node's direct effect on the margin (single removals, see cptn_edges.py).
Usage: python cptn_edges_report.py EDGES.jsonl [CHAINS_PER_UNIT] [MIN_UNITS]
"""
import collections
import json
import sys


def name(n):
    return f"L{n['l']}{'H' if n['g'] else 'N'}{n['j']}"


def word(n):
    return "/".join(w.strip() for w in n["w"] if w.strip())[:28]


def chains(r, k):
    N = r["nodes"]
    into = collections.defaultdict(list)
    for a, b, s, _ in r["edges"]:
        if s > 0:
            into[b].append((a, s))
    order = sorted(range(len(N)), key=lambda i: (N[i]["l"], 0 if N[i]["g"] else 1))
    best = {}
    for b in order:                                    # best chain from any pushed neuron to b
        c = [(1.0, [b])] if N[b]["part"] == "pool" else []
        c += [(s * best[a][0], best[a][1] + [b]) for a, s in into[b] if a in best]
        if c:
            best[b] = max(c, key=lambda t: t[0])
    ends = sorted(((best[b][0] * N[b]["out"], best[b][1]) for b in best if N[b]["out"] > 0), key=lambda t: -t[0])
    return ends[:k]


def main():
    R = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8") if x.strip()]
    k = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    mn = int(sys.argv[3]) if len(sys.argv) > 3 else max(2, len(R) // 4)
    print(f"{len(R)} decisions; margin check |core - frozen| max {max(abs(r['m_core_row'] - r['m_ref']) for r in R):.3f}; "
          f"largest effect on an earlier node {max(r['leak'] for r in R):.1e}")
    cnt, tot, wd = collections.Counter(), collections.defaultdict(float), {}
    seen, out = collections.Counter(), collections.Counter()
    for r in R:
        N = r["nodes"]
        print(f"\n{r['neg_str']!r} -> {r['pos_str']!r} ({len(N)} nodes)")
        for w, ch in chains(r, k):
            print(f"   {w:+.3f}  " + " -> ".join(f"{name(N[i])}[{word(N[i])}]" for i in ch) + " -> word")
        for n in N:
            seen[name(n)] += 1
            wd.setdefault(name(n), word(n))
            out[name(n)] += n["out"] > 0.05
        for a, b, s, _ in r["edges"]:
            if s >= 0.05:
                cnt[(name(N[a]), name(N[b]))] += 1
                tot[(name(N[a]), name(N[b]))] += s
    print(f"\nedges with share >= 5% in at least {mn} decisions (count / decisions that have both nodes):")
    both = collections.Counter()
    for r in R:
        S = {name(n) for n in r["nodes"]}
        for e in cnt:
            both[e] += e[0] in S and e[1] in S
    key = lambda e: int(e[0][1:].replace("H", "N").split("N")[0])
    for e, c in sorted(((e, c) for e, c in cnt.items() if c >= mn), key=lambda t: (key(t[0]), -t[1])):
        print(f"   {e[0]:>8s} -> {e[1]:8s} {c}/{both[e]}  mean share {100 * tot[e] / c:.0f}%   {wd[e[0]]}  ->  {wd[e[1]]}")


if __name__ == "__main__":
    main()

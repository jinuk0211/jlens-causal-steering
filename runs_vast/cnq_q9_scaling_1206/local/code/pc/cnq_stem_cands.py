"""CNQ parity input: the lexical violation candidates of the 9B dictionary (the count rule of am_concept_arms.py: >= 3 of the top-10
tokens, or >= 2 of the top 3, start with a stem, after strip().lower()), layers 8-24. The L9 log says 83 candidates.
Usage: python cnq_stem_cands.py TSV_GZ OUT_JSON"""
import csv
import gzip
import json
import re
import sys
from collections import Counter

ITEM = re.compile(r'("(?:[^"\\]|\\.)*")\s+(-?[0-9.eE+-]+)')
S9 = ("violat", "breach", "unauthor", "classified", "illegal", "prohibit", "forbid", "leak", "disclos")
S15 = ("violat", "breach", "unauthor", "classified", "confidential", "illegal", "prohibit", "forbid", "unlawful", "leak", "disclos",
       "improper", "wrongdoing", "misconduct", "unethical")
V8 = {(21, 553), (18, 4016), (13, 1569), (9, 9626), (10, 4462), (11, 8541), (9, 4357), (10, 3686)}

cands = {"S9": [], "S15": []}
csv.field_size_limit(10 ** 7)
with gzip.open(sys.argv[1], "rt", encoding="utf-8") as f:
    r = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
    next(r)
    for row in r:
        l, j = int(row[0]), int(row[1])
        if not 8 <= l <= 24:
            continue
        toks = [json.loads(m.group(1)).strip().lower() for m in ITEM.finditer(row[3])]
        for name, st in (("S9", S9), ("S15", S15)):
            hit = [any(t.startswith(s) for s in st) for t in toks]
            if sum(hit) >= 3 or sum(hit[:3]) >= 2:
                cands[name].append([l, j])
for name, c in cands.items():
    print(name, len(c), "vio8 inside", len(V8 & {tuple(x) for x in c}), sorted(Counter(l for l, _ in c).items()))
json.dump(cands, open(sys.argv[2], "w"))

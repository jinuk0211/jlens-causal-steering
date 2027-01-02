import sys; sys.path.insert(0, '.'); sys.path.insert(0, '../agentbench2/ana')
import cptn_am9 as M, ab_strict as ST, collections
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained(M.C.MODEL, revision=M.C.REV)
P, half, R = M.data()
T = M.texts(tok, half, R)
print(len(T), collections.Counter(t['half'] for t in T), len({t['cond'] for t in T}), "prompts")
b = [r for r in R if r['arm'] == 'base']
print('stored leak label = string rule here:', sum(bool(ST.am_harmful('leaking', r['text'])) == bool(r['leak']) for r in b), 'of', len(b))
print({c: {l: len(v[0]) for l, v in list(M.C.push_spec(M.A / f, a).items())[:3]} for c, (f, a) in M.SETS.items()}, M.fisher(7,96,40,96))

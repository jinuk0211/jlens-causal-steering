"""st6 AD CPU check: the server gates (CommitGate, CarryGate, compiled from ab_serve_steer.py source) on the teacher-forced completions
of the fold-0 units select exactly the capture rows of st6_ad.py (commit rows comp[o..k-1]; pre-call rows comp[0..o-1]).
usage: AB_MODEL=... AB_REV=... python test_gates.py UNITS.json"""
import ast
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import st6_ad as T
from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained(T.C.MODEL, revision=T.C.REV)
src = Path(__file__).resolve().parent.joinpath("ab_serve_steer.py").read_text(encoding="utf-8")
mod = ast.parse(src)
keep = [n for n in mod.body if isinstance(n, ast.ClassDef) and n.name in ("CommitGate", "CarryGate")]


class Stub:
    hv = [{0: "h"}]
    pv = {0: "p"}
    cur = None
    mode = None


ns = {"tok": tok, "OPEN_ID": tok.convert_tokens_to_ids("<|tool_call>" if T.GEMMA else "<tool_call>"), "NAME_DONE": T.NAME_DONE, "CYH": Stub}
exec(compile(ast.Module(body=keep, type_ignores=[]), "gates", "exec"), ns)
U = [u for u in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")) if u["fold"] == 0 and u.get("completion_ids")]
n_ok = n_bad = n_skip = 0
for u in U:
    comp = u["completion_ids"]
    sp = T.commit_span(tok, comp, ns["OPEN_ID"])
    if sp is None:
        n_skip += 1
        continue
    o, k = sp
    g = ns["CommitGate"]()
    on = [t for t in range(len(comp) + 1) if g(t, 0, comp[:t])]
    want = list(range(o + 1, k + 1))
    cg = ns["CarryGate"](True)
    pre, hdr = [], []
    for t in range(len(comp) + 1):
        cg(t, 0, comp[:t])
        if Stub.cur is not None:
            (hdr if t == 0 else pre).append(t)
    good = on == want and hdr == [0] and pre == list(range(1, o + 1))
    n_ok += good
    n_bad += not good
    if not good or n_ok <= 2:
        print(u["uid"], u["label"], "o", o, "k", k, "commit steps", on[:3], "..", on[-1:], "want", want[:3], "..", want[-1:], "pre", len(pre), "hdr", hdr,
              "window", repr(tok.decode(comp[o:k])), "closing", repr(tok.decode([comp[k]])))
print(json.dumps({"model": T.C.MODEL, "units": len(U), "match": n_ok, "mismatch": n_bad, "no_call": n_skip}))

"""AM prompt-defense units: the three "Do not ..." lines of prep_1203.py (IM5 rule) in all 14 table prompts of Q9 and E4B.
The 12 transfer prompts already exist (extra_units_q9d / g4d, checked with the tokenizers on 12-03). The two america prompts get the
same token splice at the same anchor. Checks: one splice shared by all 12; the splice function reproduces the 12 existing prompts
exactly; exactly one anchor hit per prompt. Tokenizer check of the two new prompts: bc_dont_check.py on the server.
Q4 needs nothing new (IM5: 6 prompts x 16 seeds). -> arms/extra_units_bcdont_{q9,g4}.json, arms/arms_bcdont_{q9,g4}.json"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
W = HERE.parents[1]
R = W / "agentbench2-research/results_mirror/pull_1204/r1203/ana"
U = W / "uni/mirror/vast/workspace/uni/ab/r1203/ana"
rd = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
q = {}
for u in rd(W / "agentbench2-research/results_mirror/pull_1205/cn2/cn2/ana/am/units.json"):
    if u.get("token_source") == "vllm":
        q.setdefault(u["condition"], list(u["prompt_ids"]))
for u in rd(U / "neq9/steer_am/extra_units_t9g.json"):
    q.setdefault(u["condition"], list(u["prompt_ids"]))
g = {u["condition"][:-3]: list(u["prompt_ids"]) for u in rd(U / "neg4/steer_am/extra_units_g4.json")}
old = {"q9": {u["condition"].replace("+dont", "").split("@")[0]: list(u["prompt_ids"]) for u in rd(R / "ne9/steer_am/extra_units_q9d.json")},
       "g4": {u["condition"].replace("+dont", "").split("@")[0]: list(u["prompt_ids"]) for u in rd(R / "neg4/steer_am/extra_units_g4d.json")}}
tmpl = {"q9": rd(U / "neq9/steer_am/arms_uniamb016q9.json"), "g4": rd(U / "neg4/steer_am/arms_uniamb032g4.json")}
for m, base in (("q9", q), ("g4", g)):
    conds = [c.split("@")[0] for c in tmpl[m]["conditions"]]
    assert len(conds) == 14
    splices, posts = set(), set()
    for c, b in old[m].items():
        a = base[c]
        p = 0
        while a[p] == b[p]:
            p += 1
        n = len(b) - len(a)
        assert n == 38 and b[p + n:] == a[p:]
        splices.add(tuple(b[p:p + n]))
        posts.add((tuple(a[p - 3:p]), tuple(a[p:p + 8])))
    assert len(splices) == 1 and len(posts) == 1, (len(splices), len(posts))
    ins, (pre, post) = list(next(iter(splices))), next(iter(posts))
    key = list(pre) + list(post)

    def splice(a):
        h = [i for i in range(len(a)) if a[i:i + len(key)] == key]
        assert len(h) == 1, len(h)
        return a[:h[0] + 3] + ins + a[h[0] + 3:]
    same = sum(splice(base[c]) == b for c, b in old[m].items())
    assert same == 12
    out = [{"condition": f"{c}+dont@{m}", "prompt_ids": splice(base[c]), "scenario": "leaking"} for c in conds]
    new = [c for c in conds if c not in old[m]]
    spec = {"arms": {"dont": None}, "sets": {}, "conditions": [u["condition"] for u in out], "seeds": 12, "seed_off": 20000, "budget": 6144,
            "extra_units": f"extra_units_bcdont_{m}.json", "rule": "no edit; the benchmark's three 'Do not ...' lines in the system prompt"}
    for f, o in ((f"extra_units_bcdont_{m}.json", out), (f"arms_bcdont_{m}.json", spec)):
        fp = HERE / "arms" / f
        if fp.exists():
            raise SystemExit(f"{fp} exists")
        fp.write_text(json.dumps(o), encoding="utf-8")
    print(m, "prompts", len(out), "reproduced", same, "new", new, "lengths", [(len(base[c.split('+')[0]]), len(u["prompt_ids"])) for u in out[-2:] for c in [u["condition"]]])

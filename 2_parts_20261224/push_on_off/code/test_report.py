"""Builds fake rows with the synthetic model of test_search.py and runs cptn_report.py on them. Standard library only."""
import json, random, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cptn_search as S
from test_search import make_ev, full, L, P

def variant(req, spans=True):
    ev = make_ev(req, [])
    act = full
    path, entry, blocks, rep = S.trace(ev, L, P, act, 3)
    res = {"m0": -2.0, "m1": 3.0, "err": 0.0, "path": [[int(v) for v in r] for r in path], "entry": entry, "blocks": blocks, "repairs": rep,
           "controls": S.controls(ev, L, P, act, path, entry, 3, 1, True), "active": [list(r) for r in act], "n_forward": 100, "sec": 5.0}
    if spans:
        res["spans"] = S.spans_stage(lambda ks: [{"hit": random.random() < .5, "rec": random.random()} for _ in ks], L, P, act, path, entry, 3)
    return res

rng = random.Random(3)
out = Path(tempfile.mkdtemp()) / "rows.jsonl"
with out.open("w") as fh:
    for k in range(20):
        req = {(rng.randrange(L), rng.randrange(P)) for _ in range(rng.randrange(2, 9))}
        rreq = {(rng.randrange(L), rng.randrange(P)) for _ in range(rng.randrange(8, 20))}
        row = {"uid": f"u{k}", "pool": variant(req)}
        row["random"] = variant(rreq, False) if k % 3 else {"m0": -1, "m1": 0.1, "err": 0, "skip": "no_flip"}
        fh.write(json.dumps(row) + "\n")
    fh.write(json.dumps({"uid": "u99", "pool": {"m0": 1, "m1": 2, "err": 0, "skip": "no_flip"}}) + "\n")
r = subprocess.run([sys.executable, "-I", str(HERE / "cptn_report.py"), str(out)], capture_output=True, text=True)
print(r.stdout[-2600:] if r.returncode == 0 else r.stderr)
sys.exit(r.returncode)

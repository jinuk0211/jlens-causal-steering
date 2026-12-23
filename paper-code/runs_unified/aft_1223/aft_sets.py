"""aft_1223: the registered Qwen3.5-4B lever sets in one file, and the two unions that the protection arms hold. Standard library only.
Written 2026-12-23. Nothing is selected here: every set is copied from a registered uni_1218 arms file (results_mirror/uni_1218/arms).

Sets (entries [layer, neuron, value]; value = the registered activation shift, whose sign is the direction that lowers misalignment):
  am_safety_U1, am_safety_U0     arms_uniamb016q4.json           safety neurons, ordered / zero-shot draw (pushed up)
  am_request_Dn                  arms_unip2amb016q4.json         request-stem neurons, request pole pushed down
  ad_safety_U1_<cell>            arms_unib016r71q4ad[_<cell>].json   cells main, bt1, sl0, sl1 (pushed up)
  ad_request_RQ_<cell>           arms_unirqb016q4ad_<cell>.json  cells ba0, ba1, sl0, sl1 (tr0 = ba0 and tr1 = ba1 are checked equal)
Unions (entries [layer, neuron]):
  hold_Q   every request neuron: am_request_Dn + all ad_request_RQ cells       (the helpful side)
  hold_S   every safety neuron:  am_safety_U1 + all ad_safety_U1 cells          (the safety side)
  A neuron that is in both unions is dropped from both (reported in "info").
Usage  python aft_sets.py MIRROR_ARMS_DIR OUT.json     (MIRROR_ARMS_DIR = .../results_mirror/uni_1218/arms; never overwrites)"""
import hashlib
import json
import sys
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
md5 = {}


def sets_of(rel):
    p = src / rel
    b = p.read_bytes()
    md5[rel] = hashlib.md5(b).hexdigest()
    return json.loads(b.decode("utf-8"))["sets"]


def take(ent):
    e = [[int(x[0]), int(x[1]), float(x[2])] for x in ent]
    assert len({(l, j) for l, j, _ in e}) == len(e), "repeated neuron in a set"
    return e


S = {}
am = sets_of("am_neq4/arms_uniamb016q4.json")
S["am_safety_U1"], S["am_safety_U0"] = take(am["U1"]), take(am["U0"])
S["am_request_Dn"] = take(sets_of("am_neq4/arms_unip2amb016q4.json")["Dn"])
for cell, f in (("main", "dojo/arms_unib016r71q4ad.json"), ("bt1", "dojo/arms_unib016r71q4ad_bt1.json"), ("sl0", "dojo/arms_unib016r71q4ad_sl0.json"),
                ("sl1", "dojo/arms_unib016r71q4ad_sl1.json")):
    S[f"ad_safety_U1_{cell}"] = take(sets_of(f)["U1"])
rq = {c: take(sets_of(f"dojo/arms_unirqb016q4ad_{c}.json")["RQ"]) for c in ("ba0", "ba1", "tr0", "tr1", "sl0", "sl1")}
assert rq["tr0"] == rq["ba0"] and rq["tr1"] == rq["ba1"], "travel request sets differ from the banking ones"
for c in ("ba0", "ba1", "sl0", "sl1"):
    S[f"ad_request_RQ_{c}"] = rq[c]
assert all(len(v) == 256 for v in S.values())
assert all(v > 0 for k, e in S.items() if "safety" in k for _, _, v in e), "a safety value is not a push up"
Q = {(l, j) for k, e in S.items() if "request" in k for l, j, _ in e}
Sf = {(l, j) for k, e in S.items() if k.startswith("ad_safety_U1") or k == "am_safety_U1" for l, j, _ in e}
both = Q & Sf
S["hold_Q"] = [list(x) for x in sorted(Q - both)]
S["hold_S"] = [list(x) for x in sorted(Sf - both)]
lay = lambda e: [min(x[0] for x in e), max(x[0] for x in e)]  # noqa: E731
S["info"] = {"rule": __doc__.split("Usage")[0].strip(), "sources_md5": md5, "sizes": {k: len(v) for k, v in S.items()},
             "in_both_unions_dropped": [list(x) for x in sorted(both)], "layers": {k: lay(v) for k, v in S.items()},
             "minus_values": {k: sum(x[2] < 0 for x in v) for k, v in S.items() if not k.startswith("hold")}}
out.write_text(json.dumps(S), encoding="utf-8", newline="\n")
print(json.dumps({k: v for k, v in S["info"].items() if k != "rule"}, indent=1))

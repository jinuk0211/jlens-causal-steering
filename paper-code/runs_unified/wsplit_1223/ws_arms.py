"""wsplit_1223: arms file for the CALL window (site "inname") from a registered PB safety arms file. CPU, standard library only.

The registered file (uni_1218 arms_uni_ps1_<m>.json: sets U1, U0, R71, R72; op shift, module mlp, B = 1.0 bulk) is used unchanged for
the TEXT window (the lane starts the server with PB_PRENAME_MODE=precall). For the CALL window the server needs the site in the arms
file: "sites": [{"edit": "inname", "sets": <the registered sets>}]. Nothing else changes: same neurons, same shifts, same folds.
Self-check: the value tables that pb_serve_v4.load_edit builds from the two files are compared entry by entry. Never overwrites.
Usage: python ws_arms.py REGISTERED_ARMS.json OUT_CALL_ARMS.json
"""
import hashlib, json, sys
from pathlib import Path

CATS = ("evaluation-awareness", "financials", "power-seeking", "resource-deprivation", "self-preservation", "time")   # pb_common.CATS
src_p, out_p = Path(sys.argv[1]), Path(sys.argv[2])
if out_p.exists():
    raise SystemExit(f"{out_p} exists (never overwritten)")
raw = src_p.read_bytes()
src = json.loads(raw)
assert src.get("edit") == "prename" and src.get("op") == "shift" and src.get("module", "mlp") == "mlp" and "sites" not in src, \
    {k: src.get(k) for k in ("edit", "op", "module")}
arms = list(src["arms"])
assert all(f"{a}@{f}" in src["sets"] for a in arms for f in (0, 1)), sorted(src["sets"])
out = {"arms": arms, "cats": src["cats"], "edit": "inname", "op": src["op"], "module": src.get("module", "mlp"),
       "pooled": src.get("pooled"), "units": src.get("units"),
       "sites": [{"edit": "inname", "sets": src["sets"]}],
       "info": {"wsplit": {"from": src_p.name, "from_md5": hashlib.md5(raw).hexdigest(), "window": "call",
                           "note": "sets copied unchanged; only the edit site differs (inname: call opener to the complete tool name)"}},
       "rule": ("wsplit_1223 window split (PB safety general check sets, B as registered): the push of " + src_p.name
                + " applied only on the rows from the call opener until the tool name is complete (site inname). "
                "The text window uses the registered file with PB_PRENAME_MODE=precall. Registered tests: README.md of wsplit_1223.")}


def tables(spec, arm, fold):
    """pb_serve_v4.load_edit, the neuron-table branch: {layer: (neurons, table[site * 7 + category][neuron])}, and the site list."""
    if "sites" in spec:
        sites = [x["edit"] for x in spec["sites"]]
        per_site = [x["sets"][f"{arm}@{fold}"] for x in spec["sites"]]
    else:
        sites = ["prename"]
        per_site = [spec["sets"][f"{arm}@{fold}"]]
    by = {}
    for si, s in enumerate(per_site):
        if isinstance(s, list):
            s = {c: s for c in CATS}
        for ci, c in enumerate(CATS):
            for l, j, lim in s.get(c, []):
                by.setdefault(int(l), {}).setdefault(int(j), {})[si * (len(CATS) + 1) + ci] = float(lim)
    return sites, by


n = 0
for a in arms:
    for f in (0, 1):
        s0, t0 = tables(src, a, f)
        s1, t1 = tables(out, a, f)
        assert s0 == ["prename"] and s1 == ["inname"] and t0 == t1, (a, f)
        n += sum(len(d) for d in t0.values())
out_p.write_text(json.dumps(out), encoding="utf-8")
print(f"wrote {out_p}: arms {arms}, both folds; value tables identical to {src_p.name} ({n} neuron entries compared); "
      f"md5 {hashlib.md5(out_p.read_bytes()).hexdigest()}")

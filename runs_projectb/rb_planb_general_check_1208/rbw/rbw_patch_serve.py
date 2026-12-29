"""Adds the _mgt arm to rb/dojo/ana_g12/ab_serve_steer.py (12-09 rbw): the _mtr block-output adds (c x norm[l] x vec, several layers),
applied instead on the generated tokens of requests whose prompt holds a tool result (the decision turn), not on the tool-result
positions. Gemma marks tool results with <|tool_response>, so the request test uses tool_result_mask, not the Qwen tag string."""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
if "_mgt" in s:
    print("already patched")
    sys.exit(0)
Path(str(p) + ".pre_mgt").write_text(s, encoding="utf-8")
a = 'ARM.endswith(("_gtr", "_rtr", "_ntr", "_mtr", "_tr"))'
assert s.count(a) == 1
s = s.replace(a, 'ARM.endswith(("_gtr", "_rtr", "_ntr", "_mtr", "_mgt", "_tr"))')
a = 'elif ARM.endswith("_mtr"):\n'
assert s.count(a) == 1
s = s.replace(a, '''elif ARM.endswith("_mgt"):
    import ab_ne as NEM
    x = json.loads((A / "ne" / "steer_dojo" / os.environ["AB_ARMFILE"]).read_text(encoding="utf-8"))
    am = x["arms"][ARM]
    dd = x["dirs"][am["dir"]]
    EDIT = {("res", int(l)): C.Edit("add", vec=torch.tensor(float(am["c"]) * float(v["norm"]) * np.asarray(v["vec"], dtype=np.float64),
                                                         dtype=torch.float32), alpha=1.0) for l, v in dd.items()}
    GEN_AFTER_TOOL = "mask"
    C.log(f"arm {ARM}: block-output add at {len(EDIT)} layers ({len(x['sets'][am['dir']])} neurons), c {am['c']}, "
          f"generated tokens of requests with a tool result")
''' + a)
a = '        if GEN_AFTER_TOOL and "<tool_response>" not in tok.decode(ids):\n            edit = {}\n'
assert s.count(a) == 1
s = s.replace(a, '''        if GEN_AFTER_TOOL == "mask":
            if not bool(np.any(NEM.tool_result_mask(tok, ids))):
                edit = {}
        elif GEN_AFTER_TOOL and "<tool_response>" not in tok.decode(ids):
            edit = {}
''')
p.write_text(s, encoding="utf-8")
print("patched")

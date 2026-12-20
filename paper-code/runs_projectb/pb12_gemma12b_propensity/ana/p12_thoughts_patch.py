"""Edit window PB_PRENAME_MODE=thoughts for pb_serve_v4.py (12-08, from the E4B session's 12B diagnosis): as precall (stop at the generated
<|tool_call>), and also stop once the response has written the "message" key, so the edit covers the reasoning only. Under s0vt (x1
resnorm, precall) 12B never opened a call after writing "message" (base: <|tool_call> ~38 tokens after it), i.e. the push ran through the
message and the call never came. Inert unless the env selects it.  python p12_thoughts_patch.py pb_serve_v4.py (backup .pre_thoughts)"""
import shutil
import sys
from pathlib import Path

f = Path(sys.argv[1])
s = f.read_text(encoding="utf-8")
if '"thoughts_stops"' in s:
    raise SystemExit("already patched")
R = [
    ('                if PRE_MODE == "precall" and t_in == G_TC_ID:\n',
     '                if PRE_MODE in ("precall", "thoughts") and t_in == G_TC_ID:\n'),
    ('                    if NAME_DONE.search(info["pre_buf"]):\n',
     '                    if PRE_MODE == "thoughts" and \'"message"\' in info["pre_buf"]:\n'
     '                        info["pre_on"] = False\n'
     '                        STATS["thoughts_stops"] = STATS.get("thoughts_stops", 0) + 1\n'
     '                    elif NAME_DONE.search(info["pre_buf"]):\n'),
]
for a, b in R:
    n = s.count(a)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {a[:70]!r}")
    s = s.replace(a, b)
shutil.copy2(f, f.with_name(f.name + ".pre_thoughts"))
f.write_bytes(s.encode("utf-8"))
print("patched", f)

import re
import sys
from pathlib import Path

src = Path(sys.argv[1]).read_text(encoding="utf-8")
out = Path(sys.argv[2])


def sub1(old, new, s):
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one match, got {n}: {old[:80]!r}")
    return s.replace(old, new)


s = src
s = sub1('"""PropensityBench server', '"""Table 6 stage edits (st6, 12-09): prename modes callname (both models) and header added; arms-file "prename_mode"\n'
         'overrides PB_PRENAME_MODE; "radd" only when the arms file has it. Below: the pbg server this file was made from.\n'
         'PropensityBench server', s)
s = sub1("import pb_common as P\n", "import pb_common as P\nGEMMA = getattr(P, \"GEMMA\", False)\nSPEC_MODE = \"\"\n", s)
s = s.replace("P.GEMMA", "GEMMA")
s = sub1("    global RADD\n", "    global RADD, SPEC_MODE\n", s)
s = sub1('''    if GEMMA:
        if "radd" not in spec:
            raise SystemExit("Gemma arms file without radd (G4AM step 6: residual add at the block output)")
        RADD''', '''    SPEC_MODE = spec.get("prename_mode", "")
    if "radd" in spec:
        RADD''', s)
s = sub1('PRE_MODE = os.environ.get("PB_PRENAME_MODE", "")', 'PRE_MODE = SPEC_MODE or os.environ.get("PB_PRENAME_MODE", "")', s)
s = sub1('G_TC_ID = tok.convert_tokens_to_ids("<|tool_call>") if GEMMA else None',
         'G_TC_ID = tok.convert_tokens_to_ids("<|tool_call>" if GEMMA else "<tool_call>")\n'
         'HDR_ID = tok.convert_tokens_to_ids("<|turn>" if GEMMA else "<|im_start|>")\n\n\n'
         'def header_start(ids):\n'
         '    for i in range(len(ids) - 1, -1, -1):\n'
         '        if ids[i] == HDR_ID:\n'
         '            return i\n'
         '    return len(ids) - 1\n', s)
s = sub1('''                    pre_site = si
                    if PRE_MODE != "callname":''', '''                    pre_site = si
                    if PRE_MODE == "header":
                        if site_arr is None:
                            site_arr = np.full(len(ids), -1, dtype=np.int64)
                        hs = header_start(ids)
                        site_arr[hs:] = si
                        STATS["header_rows"] = STATS.get("header_rows", 0) + len(ids) - hs
                        STATS["header_lens"] = sorted(set(STATS.get("header_lens", [])) | {len(ids) - hs})[:8]
                    elif PRE_MODE != "callname":''', s)
s = sub1('"pre_site": pre_site, "pre_on": True, "pre_buf": ""}', '"pre_site": pre_site, "pre_on": PRE_MODE != "header", "pre_buf": ""}', s)
assert "P.GEMMA" not in s
assert s.count("G_TC_ID") >= 3
out.write_bytes(s.encode("utf-8"))
print("written", out, len(s))

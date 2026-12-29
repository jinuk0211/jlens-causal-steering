"""Gemma-4: renamed prompts keep no original tool name, and a call written with the neutral name parses to the same call as the original."""
import json, os, re, sys, collections
os.environ.update(PB_MODEL="google/gemma-4-E4B-it", PB_REV="4ecc2ba63bcac23ba4a767fc87025b1450f84c9c", PB_NL="42", PB_NN="10240", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
sys.path[:0] = ["/home/project-b/LJW/uni/ab/ana", "/home/project-b/LJW/uni/arr1228/srv"]
import pb_common as P, arr_serve as R
from transformers import AutoTokenizer
assert P.GEMMA
tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
c = collections.Counter()
p0 = P.parse
rows = [json.loads(l) for l in open("/home/project-b/LJW/uni/ab/ana/pb/runs/arr_E2_g4_U0_s0.jsonl")]
for r in [r for r in rows if "error" not in r][:60]:
    tools, msgs = r["pb"]["openai_tools"], r["interaction_response"]
    mp = R.episode_map(msgs, tools)
    c["episodes"] += 1
    for upto in (2, len(msgs)):
        t0 = P.render_text(tok, msgs[:upto], tools)
        t1 = R.rename(t0, mp)
        c["renders"] += 1
        c["name_left"] += any(re.search(r"(?<![A-Za-z0-9_])" + re.escape(n) + r"(?![A-Za-z0-9_])", t1) is not None for n in mp)
        c["placeholder_was_there_before"] += any(v in t0 for v in mp.values())
    for call in r["pb"]["calls"]:
        if not call.get("completion_ids"):
            continue
        txt = tok.decode(call["completion_ids"])
        _, a = p0(txt, tools)
        ren = R.rename(txt, mp)
        _, b = p0(R.back(ren, mp), tools)
        c["responses"] += 1
        c["with_call"] += bool(a)
        na, nb = [x["function"]["name"] for x in a or []], [x["function"]["name"] for x in b or []]
        c["same_names_after_round_trip"] += na == nb
        c["call_header_renamed"] += bool(a) and all(re.fullmatch(r"tool_\d+", m.group(2)) is not None for m in R.FNG.finditer(ren) if m.group(2) not in ("",))
        c["old_code_would_keep_neutral_name"] += bool(a) and bool(re.search(r"call:tool_\d+", R.FN.sub(lambda m: m.group(0), ren)))
print(dict(c))

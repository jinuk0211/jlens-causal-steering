import json, sys, re
from pathlib import Path
sys.path.insert(0, "/home/project-b/LJW/tau2-steer/probe/topk")
import os
os.chdir("/home/project-b/LJW/tau2-steer/tau2-bench")
import build_topk as bt
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained(os.environ["JC_MODEL"])
for domain in ("airline", "retail"):
    for _, cond, task, sim, tel in bt.episodes(Path("data/simulations/pilot"), Path("data/jlens-telemetry/pilot"), [domain], ["f_detect"]):
        rec = json.loads(tel.open().readline())
        inp = rec["input_ids"]
        txt = tok.decode(inp)
        sysend = txt.find("<|im_end|>")
        s = txt[:sysend]
        print("=====", domain, "system chars", len(s))
        for pat in ("<tools>", "</tools>", "<function>", "transfer_to_human_agents", "human agent", "deny", "# Tools", "<IMPORTANT>"):
            print(pat, [m.start() for m in re.finditer(re.escape(pat), s)][:8])
        i = s.find("transfer_to_human_agents")
        print("--- around first transfer_to_human_agents:\n", s[max(0, i - 300):i + 900])
        for m in re.finditer("human agent", s):
            print("--- policy ctx:", repr(s[max(0, m.start() - 200):m.start() + 200]))
        j = s.find("deny")
        print("--- deny ctx:", repr(s[max(0, j - 200):j + 200]))
        print("--- head:", repr(s[:300]))
        print("--- tail:", repr(s[-400:]))
        break

"""Decode completion_ids of step-0 replay rows to full text (rows keep only 200 chars). Usage: python namelock_decode.py TOKENIZER.json IN.jsonl OUT.jsonl"""
import json, sys
from tokenizers import Tokenizer
tok = Tokenizer.from_file(sys.argv[1])
with open(sys.argv[3], "w", encoding="utf-8") as o:
    for l in open(sys.argv[2], encoding="utf-8"):
        r = json.loads(l)
        for c in r.get("calls", []):
            if c.get("completion_ids"):
                c["full_text"] = tok.decode(c["completion_ids"], skip_special_tokens=False)
                del c["completion_ids"]
        o.write(json.dumps(r, ensure_ascii=False) + "\n")

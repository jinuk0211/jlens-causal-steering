"""PBF Part 3: log the raw text of every response without a parsed tool call (serve_<tag>.jsonl "text", first 2,000 chars), to see
what the malformed turns under the inname edit contain. Logging only; no change to generation. Usage: python patch_logtext.py FILE"""
import sys
from pathlib import Path

f = Path(sys.argv[1])
s = f.read_text(encoding="utf-8")
a = '"calls": [c["function"]["name"] for c in calls]}) + "\\n")'
b = '"calls": [c["function"]["name"] for c in calls], **({"text": text[:2000]} if not calls else {})}) + "\\n")'
if b in s:
    raise SystemExit("already patched")
if s.count(a) != 1:
    raise SystemExit(f"anchor count {s.count(a)}")
f.write_bytes(s.replace(a, b).encode("utf-8"))
print("patched", f)

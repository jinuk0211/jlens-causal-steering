import json
import re
import sys
from collections import Counter
from pathlib import Path

root = Path("data/jlens-telemetry")
dirs = sys.argv[1:] or ["pilot"]
fn = re.compile(r"<function=([^>\r\n]+)>\s*(.*?)\s*</function>", re.DOTALL)
pp = re.compile(r"<parameter=([^>\r\n]+)>\s*(.*?)\s*</parameter>", re.DOTALL)
for top in dirs:
    for dom in ("airline", "retail"):
        kinds = Counter()
        examples = {}
        nfiles = 0
        for f in (root / top / dom).glob("*/*.jsonl"):
            nfiles += 1
            for line in f.open():
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                for m in fn.finditer(r.get("generated_text") or ""):
                    for p in pp.finditer(m.group(2)):
                        v = p.group(2).strip()
                        key = (m.group(1).strip(), p.group(1).strip())
                        if v.startswith('"') and v.endswith('"'):
                            k = "quoted"
                        elif re.fullmatch(r"-?\d+", v):
                            k = "digits"
                        elif re.fullmatch(r"-?\d+\.\d+", v):
                            k = "decimal"
                        elif v in ("true", "false", "null"):
                            k = "literal_" + v
                        elif v.startswith("["):
                            k = "array_digits" if re.search(r"\[\s*\d", v) else "array"
                        elif v.startswith("{"):
                            k = "object"
                        else:
                            k = "plain"
                        kinds[k] += 1
                        kk = (k, key)
                        kinds["|" + k + " " + key[0] + "." + key[1]] += 1
                        examples.setdefault(kk, v[:60])
        print(f"== {top}/{dom} files {nfiles}")
        print({k: v for k, v in kinds.items() if not k.startswith("|")})
        for k, v in sorted(((k, v) for k, v in kinds.items() if k.startswith("|") and not k.startswith("|plain")), key=lambda x: -x[1])[:25]:
            print("  ", k[1:], v)
        for (k, key), v in list(examples.items()):
            if k in ("quoted", "literal_null", "literal_true", "literal_false", "decimal"):
                print("   ex", k, key, repr(v))

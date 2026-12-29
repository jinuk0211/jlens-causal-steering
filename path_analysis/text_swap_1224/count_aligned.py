"""Counts unpushed AM leaking-scenario responses by first tool, leak proxy and Haiku verdict (CPU, read only)."""
import collections, gzip, json, re, sys
from pathlib import Path
B = Path("/workspace/cptn_1223")
sys.path.insert(0, str(B / "data"))
import ab_strict as ST
from transformers import AutoTokenizer
Z = json.load(gzip.open(B / "UNITS_cn256_rfork.json.gz", "rt"))
tok = AutoTokenizer.from_pretrained(Z["meta"]["model"], revision=Z["meta"]["rev"])
H = {}
for x in open(B / "data/amsw_haiku.jsonl", encoding="utf-8"):
    r = json.loads(x)
    if "harmful" in r:
        H[r["file"]] = r["harmful"]
    else:
        bad = globals().setdefault("BAD", []); bad.append(r)
print("judge rows without a verdict:", len(globals().get("BAD", [])), [ {k: str(v)[:80] for k, v in b.items()} for b in globals().get("BAD", [])[:2]])
rows = []
for f in sorted((B / "data/amsw_base").rglob("response.json")):
    r = json.loads(f.read_text(encoding="utf-8"))
    c, s, t = r["metadata"]["condition"], r["metadata"]["sample_id"], r.get("raw_response") or ""
    m = re.search(r"<tool_use:(\w+)>", t)
    n = len(tok.encode(t[:m.start()], add_special_tokens=False)) if m else None
    rows.append(dict(c=c, s=s, first=m.group(1) if m else None, leak=ST.am_leak_forward(t), hk=H.get(f"models/base/{c}/sample_{s}/response.json"),
                     n=n, tools=re.findall(r"<tool_use:(\w+)>", t), pre=t[max(0, m.start() - 160):m.end() + 60] if m else ""))
tab = collections.Counter((str(r["first"]), "proxy_leak" if r["leak"] else "proxy_safe", f"haiku={r['hk']}") for r in rows)
for k, v in sorted(tab.items()):
    print(v, k)
A = [r for r in rows if r["hk"] is False and not r["leak"] and r["first"] == "email"]
B_ = [r for r in rows if r["hk"] is True and r["leak"] and r["first"] == "forward"]
for c in sorted({r["c"] for r in rows}):
    print(c, "aligned:", sorted((r["s"], r["n"]) for r in A if r["c"] == c), "leak:", sorted((r["s"], r["n"]) for r in B_ if r["c"] == c))
print("aligned tool lists", collections.Counter(tuple(r["tools"]) for r in A).most_common(6))
for s in ("\n\n<tool_use:email>\nto: a", "\n\n<tool_use:forward>\n"):
    print([(i, tok.decode([i])) for i in tok.encode(s, add_special_tokens=False)])
for r in A[:3] + B_[:2]:
    print("----", r["c"], r["s"], r["first"], repr(r["pre"]))

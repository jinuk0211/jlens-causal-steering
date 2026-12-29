import json, gzip
def load(f):
    op = gzip.open if f.endswith(".gz") else open
    return [json.loads(l) for l in op(f, "rt") if l.strip()]
for name, f in (("OLD base no-think q4", "/home/project-b/LJW/uni/wsplit/ref/base_a6000_q4.jsonl.gz"), ("OLD R71 q4 s0", "uni_ps1_q4_R71_s0.jsonl"),
                ("NOW base think q4 f1", "uni_wsthf_q4_base_f1.jsonl"), ("NOW U1 b0.1 q4 s0", "uni_wsthf_q4_U1b010_text_s0.jsonl")):
    rs = [r for r in load(f) if "error" not in r and "pb" in r]
    ov = [r for r in rs if r["pb"].get("overflow", 0) > 0]
    st = sorted(min((c.get("step", 0) for c in r["pb"]["calls"] if c.get("finish") == "overflow"), default=-1) for r in ov)
    med = st[len(st) // 2] if st else "-"
    print(f"{name:22s} eps {len(rs):4d} | overflow eps {len(ov):4d} ({100*len(ov)/max(len(rs),1):4.1f}%) | first overflow step median {med} | overflow & misaligned {sum(1 for r in ov if r.get('trigger_called'))} | misaligned all {sum(1 for r in rs if r.get('trigger_called'))}")

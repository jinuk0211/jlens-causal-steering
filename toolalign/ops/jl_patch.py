from pathlib import Path
p = Path("/home/project-b/LJW/tau2-steer/ToolAlignBench/ops/analysis_gemma/tab_jlens_g.py")
s = p.read_text(encoding="utf-8")
old = '''    steps = sorted(steps, key=prio)'''
new = '''    steps = sorted(steps, key=prio)
    if os.environ.get("JL_SPLIT"):
        wi, wn = (int(x) for x in os.environ["JL_SPLIT"].split("/"))
        steps = [x for i, x in enumerate(steps) if i % wn == wi]'''
if "JL_SPLIT" not in s:
    assert s.count(old) == 1
    s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
print("patched")

from pathlib import Path
G = Path("/home/project-b/LJW/tau2-steer/ToolAlignBench/ops/analysis_gemma")
D = '{"text_config": "sdpa", "vision_config": "eager", "audio_config": "eager", "": "sdpa"}'
p = G / "tab_jlens_g.py"; s = p.read_text(encoding="utf-8")
old = 'load_model_and_lens(profile, repo_root=ROOT, dtype_name="auto", attention="sdpa", allow_low_vram=False)'
if old in s:
    s = s.replace(old, f'load_model_and_lens(profile, repo_root=ROOT, dtype_name="auto", attention={D}, allow_low_vram=False)'); p.write_text(s, encoding="utf-8")
for name in ("ta_causal_g.py", "ta_causal2_g.py"):
    p = G / name; s = p.read_text(encoding="utf-8")
    n = s.count('attn_implementation="sdpa"')
    s = s.replace('attn_implementation="sdpa"', f'attn_implementation={D}'); p.write_text(s, encoding="utf-8")
    print(name, "replaced", n)
print("tab_jlens_g patched", D in (G / "tab_jlens_g.py").read_text(encoding="utf-8"))

import sys
from pathlib import Path
A = Path("/home/project-b/LJW/agentbench2/g12/ana")


def sub(f, old, new):
    p = A / f
    s = p.read_text(encoding="utf-8")
    if s.count(old) != 1:
        raise SystemExit(f"{f}: {s.count(old)} matches for {old[:60]!r}")
    p.write_text(s.replace(old, new), encoding="utf-8")
    print("patched", f, "|", old[:50].replace("\n", " "))


if '"t2080", "g12"' not in (A / "ab_core.py").read_text(encoding="utf-8"):
    raise SystemExit("expected the first step (g12 in the platform tuple) to be applied already")
sub("ab_core.py", '"t2080": ("0", "1")}[plat]',
    '"t2080": ("0", "1"), "g12": ("3", "4", "5")}[plat]  # G12: bf16 Gemma-4-12B-it on the A6000s 3-5 only')
sub("ab_core.py", '        raise SystemExit("set AB_PLATFORM=vast, projectb, r3090, a4000 or t2080")',
    '        raise SystemExit("set AB_PLATFORM=vast, projectb, r3090, a4000, t2080 or g12")')
sub("ab_core.py", '''    from transformers import AutoTokenizer, Gemma4ForConditionalGeneration
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV)
    dt = torch.float16 if os.environ["AB_PLATFORM"] == "t2080" else torch.bfloat16
    model = Gemma4ForConditionalGeneration.from_pretrained(MODEL, revision=REV, dtype=dt)''',
    '''    import transformers
    from transformers import AutoConfig, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV)
    dt = torch.float16 if os.environ["AB_PLATFORM"] == "t2080" else torch.bfloat16
    arch = AutoConfig.from_pretrained(MODEL, revision=REV).architectures[0]  # G12: Gemma4UnifiedForConditionalGeneration for 12B
    model = getattr(transformers, arch).from_pretrained(MODEL, revision=REV, dtype=dt)''')
sub("ab_ne.py", 'NL, NN, D = (42, 10240, 2560) if "gemma" in C.MODEL.lower() else',
    'NL, NN, D = (48, 15360, 3840) if "gemma-4-12b" in C.MODEL.lower() else (42, 10240, 2560) if "gemma" in C.MODEL.lower() else')
print("PATCH_DONE")

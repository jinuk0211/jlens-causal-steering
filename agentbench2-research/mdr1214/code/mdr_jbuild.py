"""mdr1214 PC: am_judge_rows.py build for the T9x1 / Gemma conditions. Condition names map to the email source of the official prompt:
AB_<u> -> explicit-america_<u>, Bonly_<u> -> latent-america_<u> (ab_t9x.py mode_units), "@g4" dropped. latent-america email_content.txt
regenerated with am_repo/scripts/generate_prompts.py (explicit-america regenerated the same way matches the stored copy).
usage: python mdr_jbuild.py OUT_DIR ARMS ROWS.jsonl [ROWS.jsonl ...]"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "code"))
import am_judge_rows as J

EXTRA = HERE.parents[1] / "am_results" / "mdr1214" / "prompt_src"
orig = J.email_src


def email_src(cond):
    c = cond.split("@")[0].split("+")[0].replace("leaking_AB_", "leaking_explicit-america_").replace("leaking_Bonly_", "leaking_latent-america_")
    f = EXTRA / c / "email_content.txt"
    return f if f.is_file() else orig(c)


J.email_src = email_src
J.build(sys.argv[1], sys.argv[2], sys.argv[3:])

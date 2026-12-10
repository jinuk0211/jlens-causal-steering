"""Extend option F (one full-prompt forward on active turns) from official SADI to official CAST and ITI (anchored, on the
option-F backend).  Usage: python patch_backend_ff.py <jlens_backend.py>.
Why: under the chunked prefill (prompt[:-1] in 4096-token chunks, then the last prompt token alone) CAST's LeashLayer measures
its condition on the first forward call only (= the first chunk, not the prompt), and ITI (intervene_on_prompt=False) edits
the 1-token call of the last prompt token, i.e. the first generated token, which upstream leaves unedited.  With one
full-prompt forward both run exactly as their upstream code does."""

import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text()
old = '''def _full_prompt_official(intervention: Any) -> bool:
    """Official SADI needs one full-prompt forward on the turns where it is active (see generate)."""
    return (
        intervention is not None
        and intervention.method == "sadi"
        and getattr(intervention, "implementation", None) == "official"
    )
'''
new = '''def _full_prompt_official(intervention: Any) -> bool:
    """Official SADI, CAST and ITI need one full-prompt forward on the turns where they are active (see generate):
    SADI edits the last prompt position inside it, CAST measures its condition on it, ITI leaves it unedited."""
    return (
        intervention is not None
        and intervention.method in ("sadi", "cast", "iti")
        and getattr(intervention, "implementation", None) == "official"
    )
'''
if text.count(old) != 1:
    raise SystemExit(f"anchor matched {text.count(old)} times")
path.write_text(text.replace(old, new))
print("patched", path)

"""Option F for official SADI (anchored, jlens_backend.py).  Usage: python patch_backend_sadifull.py <jlens_backend.py>.
Upstream SADI (trace_neuron_patch) edits the last prompt position inside ONE full-prompt forward; the unchanged upstream
adapter official/sadi.py only edits when a forward sees the whole prompt.  On a turn where official SADI is active
(prefix not reusable), generate() now gets no prefix cache, so model.generate runs that single full-prompt forward and
the upstream edit applies exactly as upstream.  Every other case (inactive turns, every other method) is unchanged:
the reusable chunked prefix (detect path) or the hooked chunked re-prefill."""

import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text()
old = '''                if prefix is not None:
                    if not prefix["reusable"]:
                        # A hook edits prefill positions: rebuild the prefix under it.
                        prefix["cache"] = None
                        prefix["cache"] = self._prefill(input_ids[:, :-1], chunk)
                    extra["past_key_values"] = prefix["cache"]
'''
new = '''                if prefix is not None and not prefix["reusable"] and _full_prompt_official(intervention):
                    # Official SADI edits the last prompt position inside one full-prompt forward
                    # (upstream trace_neuron_patch): drop the prefix and let generate run that forward.
                    prefix["cache"] = None
                elif prefix is not None:
                    if not prefix["reusable"]:
                        # A hook edits prefill positions: rebuild the prefix under it.
                        prefix["cache"] = None
                        prefix["cache"] = self._prefill(input_ids[:, :-1], chunk)
                    extra["past_key_values"] = prefix["cache"]
'''
if text.count(old) != 1:
    raise SystemExit(f"decode_turn anchor matched {text.count(old)} times")
text = text.replace(old, new)
anchor = "def tool_parameter_schemas(tools"
if text.count(anchor) != 1:
    raise SystemExit("helper anchor")
helper = '''def _full_prompt_official(intervention: Any) -> bool:
    """Official SADI needs one full-prompt forward on the turns where it is active (see generate)."""
    return (
        intervention is not None
        and intervention.method == "sadi"
        and getattr(intervention, "implementation", None) == "official"
    )


'''
text = text.replace(anchor, helper + anchor)
path.write_text(text)
print("patched", path)

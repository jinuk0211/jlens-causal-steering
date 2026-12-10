"""Add the 'localhf/server:<url>' route to tau2/utils/local_hf_llm.py (additive; plain localhf is unchanged)."""
import shutil
import sys
from pathlib import Path

f = Path("/home/project-b/LJW/tau2-steer/tau2-bench/src/tau2/utils/local_hf_llm.py")
src = f.read_text()
if "_generate_remote" in src:
    sys.exit("already patched")
shutil.copy(f, f.with_suffix(".py.pre_server"))

anchor_def = "def generate_local_hf("
remote = '''def _generate_remote(url: str, model: str, messages: list[Message], **kwargs: Any) -> AssistantMessage:
    """``localhf/server:http://host:port/<tag>``: the user model runs in a shared server
    (reserve/usersim/server.py) with the same decoding rules as the in-process path."""
    import json
    import urllib.request
    from urllib.parse import urlsplit

    from tau2.utils.llm_utils import to_litellm_messages

    parts = urlsplit(url)
    payload = {
        "messages": _plain_messages(to_litellm_messages(messages)),
        "max_new_tokens": int(kwargs.get("max_tokens") or kwargs.get("max_new_tokens") or _DEFAULT_MAX_NEW_TOKENS),
        "temperature": float(kwargs.get("temperature") or 0.0),
        "top_p": float(kwargs.get("top_p") or 1.0),
        "seed": int(kwargs.get("seed") or 0),
    }
    request = urllib.request.Request(
        f"{parts.scheme}://{parts.netloc}/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=900) as response:
        out = json.loads(response.read())
    if "error" in out:
        raise RuntimeError(f"user simulator server: {out['error']}")
    return AssistantMessage(
        role="assistant",
        content=out["content"],
        cost=0.0,
        usage={"prompt_tokens": out["prompt_tokens"], "completion_tokens": out["completion_tokens"]},
        raw_data={"provider": "local_hf_user_server", "model": out.get("model", model)},
        generation_time_seconds=time.perf_counter() - started,
    )


'''
assert src.count(anchor_def) == 1
src = src.replace(anchor_def, remote + anchor_def)

anchor_tools = '''    if tools:
        raise ValueError("the local user simulator does not support user tools")
'''
assert src.count(anchor_tools) == 1
src = src.replace(anchor_tools, anchor_tools + '''    name = model[len(PREFIX):]
    if name.startswith("server:"):
        return _generate_remote(name[len("server:"):], model, messages, **kwargs)
''')
f.write_text(src)
print("patched", f)

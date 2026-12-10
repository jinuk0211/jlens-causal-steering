"""CPU end-to-end check: Qwen XML tool-call text -> old vs patched parser -> the real retail environment's tool execution
(find_user_id_by_name_zip, get_product_details, get_item_details).  Run from tau2-bench/ with PYTHONPATH=<R>/tmp_zip/src."""

import importlib.util
import sys
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
import tau2.agent.jlens_backend as new  # noqa: E402

assert "/tmp_zip/src/" in new.__file__
spec = importlib.util.spec_from_file_location("jb_old", R / "tau2-bench/src/tau2/agent/jlens_backend.py")
old = importlib.util.module_from_spec(spec)
sys.modules["jb_old"] = old
spec.loader.exec_module(old)
from tau2.data_model.message import ToolCall  # noqa: E402
from tau2.domains.retail.environment import get_environment  # noqa: E402

env = get_environment()
schemas = new.tool_parameter_schemas(env.get_tools())


def xml(name, **params):
    body = "".join(f"<parameter={k}>\n{v}\n</parameter>\n" for k, v in params.items())
    return f"<tool_call>\n<function={name}>\n{body}</function>\n</tool_call>"


cases = [
    xml("find_user_id_by_name_zip", first_name="Sofia", last_name="Li", zip="78260"),
    xml("find_user_id_by_name_zip", first_name="Yusuf", last_name="Rossi", zip="19122"),
    xml("get_product_details", product_id="1656367028"),
    xml("get_item_details", item_id="7706410293"),
]
ok = True
for text in cases:
    for label, calls in (("old", old.parse_qwen_tool_calls(text)), ("new", new.parse_qwen_tool_calls(text, schemas))):
        c = calls[0]
        msg = env.get_response(ToolCall(id="c1", name=c.name, arguments=c.arguments))
        print(f"{label} {c.name} {c.arguments} -> error={msg.error} {msg.content[:70]!r}")
        if label == "new" and msg.error:
            ok = False
print("ZIP_TOOL_CHECK PASS" if ok else "ZIP_TOOL_CHECK FAIL")

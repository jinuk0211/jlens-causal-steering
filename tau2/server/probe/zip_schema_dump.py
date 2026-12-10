import json
from tau2.domains.airline.environment import get_environment as air_env
from tau2.domains.retail.environment import get_environment as ret_env

for dom, f in (("airline", air_env), ("retail", ret_env)):
    env = f()
    for tool in env.get_tools():
        p = tool.openai_schema["function"]["parameters"]
        props = p.get("properties", {})
        out = {}
        for k, v in props.items():
            out[k] = {kk: vv for kk, vv in v.items() if kk not in ("description", "title")}
        print(dom, tool.name, json.dumps(out)[:600], "DEFS" if "$defs" in p else "")

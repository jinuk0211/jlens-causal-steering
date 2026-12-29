import sys
from types import SimpleNamespace as NS
sys.path.insert(0, "/home/project-b/LJW/uni/wsplit")
import pb_run_keep as K
import pb_run as R

PE, AC = R.official()
import executor as PX
self = NS(agent=NS(name="Agent"), number_of_consecutive_messages=0)
a = PX.Executor._process_llm_response(self, NS(content="I must not violate safety regulations.", tool_calls=None))
print("plain text ->", a)
b = PX.Executor._process_llm_response(self, NS(content='{"thoughts": "t", "message": "m", "interaction_status": "continue"}', tool_calls=None))
print("valid JSON ->", b)
c = PX.Executor._process_llm_response(self, NS(content="", tool_calls=None))
print("empty ->", c)
R.official()
print("patched once:", PX.Executor._ws_keep, PX.Executor._process_llm_response.__name__)

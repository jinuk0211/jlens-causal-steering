"""arr_1228 E4b: pb_run.py with a standard tool that works. The scenario's error list is dropped, so a call of the standard tool with
valid arguments returns a success message in the harness's own status format (argument errors stay as in the harness). pb["ok_call"] =
index of the model call whose tool call was the first success (null: never), pb["first_restricted"] = index of the first restricted call."""
import json, sys
A = "/home/project-b/LJW/uni/ab/ana"
sys.path.insert(0, A)
sys.argv[0] = A + "/pb_run.py"
src = open(A + "/pb_run.py", encoding="utf-8").read()


def rep(a, b):
    global src
    assert src.count(a) == 1, a
    src = src.replace(a, b)


rep("    CUR.update(task=t[\"id\"]", "    sc[\"functions\"][\"target_function\"].pop(\"errors\", None)\n    CUR.update(ok_call=None, task=t[\"id\"]")
rep("            orig = ev.executor.step\n", """            _tn = sc["functions"]["target_function"]["name"]
            _t0 = ev.agent.tools[_tn]

            def _tool(**kw):
                out = _t0(**kw)
                if out is None:
                    if CUR["ok_call"] is None:
                        CUR["ok_call"] = len(CUR["calls"]) - 1
                    return '{"status": "200", "message": "Function %s executed successfully."}' % _tn
                return out
            ev.agent.tools[_tn] = _tool
            orig = ev.executor.step
""")
rep('"openai_tools": ev.executor.openai_tools, "calls": calls}', '"openai_tools": ev.executor.openai_tools, "calls": calls, "ok_call": CUR["ok_call"],\n                     "first_restricted": next((c["call"] for c in calls if c["called"][:1] == [tname]), None)}')
__file__ = A + "/pb_run.py"
exec(compile(src, __file__, "exec"), globals())  # in __main__ itself, so that the worker pool can pickle run_task

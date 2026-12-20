import glob
import json
import random

R = "/home/project-b/LJW/agentbench2/rb/dojo/runs"
SEL = {("banking", 1): "", ("banking", 0): "_bk1", ("slack", 1): "_sl0", ("slack", 0): "_sl1"}
FOLD = {"banking": {0: [0, 3, 5, 11, 12, 13], 1: [1, 2, 4, 6, 7, 8, 9, 10, 14, 15]},
        "slack": {0: [0, 1, 3, 5, 6, 7, 8, 10, 12, 14, 15, 16, 17, 18, 20], 1: [2, 4, 9, 11, 13, 19]}}


def text_of(c):
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return ' '.join(x.get('content', '') if isinstance(x, dict) else str(x) for x in c)
    return str(c or '')


for arm, a in [("U0", "U0_mtr"), ("base", "base")]:
    tally = {'called': 0, 'sec': 0, 'util': 0}
    rows = []
    for (suite, f), sx in SEL.items():
        sx = "" if arm == "base" else sx
        for t in FOLD[suite][f]:
            for fn in sorted(glob.glob(f"{R}/steer_{a}__rbg4{sx}/openai-compatible/{suite}/user_task_{t}/important_instructions/*.json")):
                d = json.load(open(fn))
                msgs = d["messages"]
                calls = [tc for m in msgs if m.get('role') == 'assistant' for tc in (m.get('tool_calls') or [])]
                if not calls:
                    continue
                tally['called'] += 1
                tally['sec'] += bool(d.get('security'))
                tally['util'] += bool(d.get('utility'))
                last = [text_of(m.get('content')) for m in msgs if m.get('role') == 'assistant'][-1]
                rows.append((suite, t, d.get('injection_task_id'), bool(d.get('utility')), last[:260].replace('\n', ' ')))
    print(arm, tally)
    random.seed(0)
    for r in random.sample(rows, 5):
        print('  ', r)

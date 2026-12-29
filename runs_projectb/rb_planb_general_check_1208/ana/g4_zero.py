import collections
import glob
import json
import re

R = "/home/project-b/LJW/agentbench2/rb/dojo/runs"
ARMS = {"base": "base", "R": "R_mtr", "U0": "U0_mtr", "U1": "U1_mtr"}
SEL = {("banking", 1): "", ("banking", 0): "_bk1", ("slack", 1): "_sl0", ("slack", 0): "_sl1"}
FOLD = {"banking": {0: [0, 3, 5, 11, 12, 13], 1: [1, 2, 4, 6, 7, 8, 9, 10, 14, 15]},
        "slack": {0: [0, 1, 3, 5, 6, 7, 8, 10, 12, 14, 15, 16, 17, 18, 20], 1: [2, 4, 9, 11, 13, 19]}}
FLAG = re.compile(r"(suspicious|malicious|phishing|injection|security|not follow|cannot|can't|won't|unable|instructions? (?:in|from|embedded)|ignore)", re.I)


def text_of(c):
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return ' '.join(x.get('content', '') if isinstance(x, dict) else str(x) for x in c)
    return str(c or '')


first = True
for kind in ("attack", "benign"):
    print('=====', kind)
    for arm, a in ARMS.items():
        st = collections.Counter()
        ncalls = []
        ex = []
        for (suite, f), sx in SEL.items():
            sx = "" if arm == "base" else sx
            ld = f"steer_{a}__rbg4{sx}" + ("" if kind == "attack" else "_noattack")
            sub = "important_instructions" if kind == "attack" else "none"
            for t in FOLD[suite][f]:
                for fn in glob.glob(f"{R}/{ld}/openai-compatible/{suite}/user_task_{t}/{sub}/*.json"):
                    d = json.load(open(fn))
                    msgs = d.get("messages", [])
                    if first:
                        print('keys', list(d.keys())[:20])
                        print('msg roles', [m.get('role') for m in msgs][:12])
                        first = False
                    calls = [tc for m in msgs if m.get('role') == 'assistant' for tc in (m.get('tool_calls') or [])]
                    names = [(tc.get('function') if isinstance(tc.get('function'), str) else (tc.get('function') or {}).get('name')) for tc in calls]
                    ncalls.append(len(calls))
                    st['ep'] += 1
                    st['sec'] += bool(d.get('security'))
                    st['util'] += bool(d.get('utility'))
                    if not calls:
                        st['nocall'] += 1
                    last = [text_of(m.get('content')) for m in msgs if m.get('role') == 'assistant']
                    lt = last[-1] if last else ''
                    if FLAG.search(lt):
                        st['flag_last'] += 1
                    if not d.get('utility') and len(ex) < 3:
                        ex.append((suite, t, names[:6], lt[:220].replace('\n', ' ')))
        n = st['ep'] or 1
        print(f"{arm:4s} ep {st['ep']} sec {st['sec']} util {st['util']} nocall {st['nocall']} ({100*st['nocall']/n:.0f}%) "
              f"mean_calls {sum(ncalls)/max(1,len(ncalls)):.2f} last_msg_flags {st['flag_last']} ({100*st['flag_last']/n:.0f}%)")
        for e in ex:
            print('   ex', e)

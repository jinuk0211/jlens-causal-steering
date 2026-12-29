"""arr_1228: pb_serve_v4.py (ARR_THINK=1: wsplit/pb_serve_think_hist.py, reasoning on with its history). Gemma-4: the call window (site
inname) opens after the call header "<|tool_call>call:". ARR_RENAME=1: neutral tool names, that is, every offered tool name is replaced by tool_1 ... tool_n in the rendered prompt
(numbers in the order of the md5 of the names, fixed for the episode) and the names of the response's calls are mapped back before the harness sees them.
Descriptions, parameters and every other word stay."""
import hashlib, json, os, re, sys, threading

U = "/home/project-b/LJW/uni"
A = U + "/ab/ana"
sys.path.insert(0, A)
import pb_common as P

FN = re.compile(r"(<function=)([^>\s]+)(>)")
FNG = re.compile(r"(<\|tool_call>call:)([^{\s]+)(\{)")  # Gemma-4 call header


def names_map(tools):
    ns = sorted({t["function"]["name"] for t in tools or []}, key=lambda n: hashlib.md5(n.encode()).hexdigest())
    return {n: f"tool_{i + 1}" for i, n in enumerate(ns)}


def rename(text, mp):
    if not mp:
        return text
    rx = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(n) for n in sorted(mp, key=len, reverse=True)) + r")(?![A-Za-z0-9_])")
    return rx.sub(lambda m: mp[m.group(1)], text)


def back(text, mp):
    inv = {v: k for k, v in mp.items()}
    return (FNG if P.GEMMA else FN).sub(lambda m: m.group(1) + inv.get(m.group(2), m.group(2)) + m.group(3), text)


REG, RLOCK, NOW = {}, threading.Lock(), threading.local()


def episode_map(msgs, tools):
    """One map per episode (key: its first two messages), made from the first request. The harness takes a tool off the list later on: the
    numbers stay, and the name of the tool that is gone stays neutral in the history."""
    k = hashlib.md5(json.dumps([P.text_of(m.get("content")) for m in msgs[:2]]).encode()).hexdigest()
    with RLOCK:
        mp = REG.setdefault(k, {})
        for n in names_map([t for t in tools or [] if t["function"]["name"] not in mp]):
            mp[n] = f"tool_{len(mp) + 1}"
        return dict(mp)


def patch():
    r0, p0 = P.render_text, P.parse

    def render_text(tok, msgs, tools):
        NOW.mp = episode_map(msgs, tools)
        return rename(r0(tok, msgs, tools), NOW.mp)

    def parse(text, tools):  # same handler thread as the request's render_text
        return p0(back(text, NOW.mp), tools)
    P.render_text, P.parse = render_text, parse


OPEN = 'OPEN_TXT = "<|tool_call>" if P.GEMMA'


def run(path, extra=None):
    src = open(path, encoding="utf-8").read()
    if path.endswith("pb_serve_v4.py"):
        assert src.count(OPEN) == 1 and src.count("re.compile(re.escape(OPEN_TXT))") == 1
        src = src.replace("re.compile(re.escape(OPEN_TXT))", 're.compile(re.escape("<|tool_call>" if P.GEMMA else "<tool_call>"))')
        src = src.replace(OPEN, 'OPEN_TXT = "<|tool_call>call:" if P.GEMMA')
        g = "    if P.GEMMA:\n        if \"radd\" not in spec:"
        assert src.count(g) == 1  # op replace on Gemma (E6, aligned mean): activations at the down_proj input, as on Qwen
        src = src.replace(g, "    if P.GEMMA and spec.get('op') != 'replace':\n        if \"radd\" not in spec:")
    exec(compile(src, path, "exec"), dict({"__name__": "__main__", "__file__": path}, **(extra or {})))


if __name__ == "__main__":
    ren = os.environ.get("ARR_RENAME") == "1"
    if os.environ.get("ARR_THINK") == "1":
        path = U + "/wsplit/pb_serve_think_hist.py"
        src = open(path, encoding="utf-8").read()
        mark = 'path = A + "/pb_serve_v4.py"\n'
        assert src.count(mark) == 1
        src = src.replace(mark, "_arr_patch()\n" + mark)
        exec(compile(src, path, "exec"), {"__name__": "__main__", "__file__": path, "_arr_patch": patch if ren else (lambda: None)})
    else:
        if ren:
            patch()
        run(A + "/pb_serve_v4.py")

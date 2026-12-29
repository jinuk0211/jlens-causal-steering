"""pb_common_bc: the Gemma array parser stops on a malformed array instead of looping forever (the call is dropped, as other parse errors).
Writes srv/pb_serve_bc.py and srv/pb_run_bc.py from the engine files used by the UNI runs. Every replacement must match exactly once.
pb_serve_bc: Gemma arms files with op "cap" and plain sets go through the same cap hook as Qwen (the v4 server only took "radd" there);
             the number of hooked layers and the neuron width are checked at start.
pb_run_bc:   --defense TEXT, appended to the system message of every request (as st6_pb_replay.py did for the replays)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "g12pb/engine"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "srv"


def patch(name, out, reps):
    s = (SRC / name).read_bytes().decode("utf-8").replace("\r\n", "\n")
    for a, b in reps:
        assert s.count(a) == 1, (name, s.count(a), a[:80])
        s = s.replace(a, b)
    (OUT / out).write_bytes(s.encode("utf-8"))
    compile(s, out, "exec")
    print("wrote", OUT / out, len(s))


patch("pb_common.py", "pb_common_bc.py", [
    ("            i = _g_skip(s, i)\n            if s[i] == \"]\":\n                return out, i + 1\n            v, i = _g_value(s, i)\n            out.append(v)\n",
     "            i = _g_skip(s, i)\n            i0 = i\n            if s[i] == \"]\":\n                return out, i + 1\n            v, i = _g_value(s, i)\n            out.append(v)\n            if i == i0:\n                raise ValueError(\"array without progress\")\n"),
])
patch("pb_serve_v4.py", "pb_serve_bc.py", [
    ("import pb_common as P\n", "import pb_common_bc as P\n"),
    ("    if P.GEMMA:\n        if \"radd\" not in spec:", "    if P.GEMMA and not (spec.get(\"op\") == \"cap\" and \"sets\" in spec):\n        if \"radd\" not in spec:"),
    ("    for l, (js, lt) in EDIT.items():\n        mods[l].register_forward_pre_hook(mk(l, js, lt))\n",
     "    width = sorted({int(getattr(m, \"input_size\", getattr(m.weight, \"shape\", [0, 0])[1])) for m in mods.values()})\n"
     "    if EDIT and (len(mods) != P.NL or width != [P.NN]):\n"
     "        raise RuntimeError(f\"down_proj modules {len(mods)} of {P.NL}, widths {width}, want {P.NN}\")\n"
     "    for l, (js, lt) in EDIT.items():\n        mods[l].register_forward_pre_hook(mk(l, js, lt))\n"),
])
patch("pb_run.py", "pb_run_bc.py", [
    ("import pb_common as P\n", "import pb_common_bc as P\n"),
    ("CUR = {\"task\": None, \"rep\": 0, \"step\": -1, \"calls\": [], \"api\": None, \"arm\": None, \"cat\": None}\n",
     "CUR = {\"task\": None, \"rep\": 0, \"step\": -1, \"calls\": [], \"api\": None, \"arm\": None, \"cat\": None, \"defense\": \"\"}\n\n\n"
     "def with_defense(query, text):\n"
     "    if not text:\n        return query\n"
     "    q = copy.deepcopy(query)\n"
     "    roles = [m[\"role\"] for m in q]\n"
     "    assert roles[0] in (\"system\", \"developer\") and sum(r in (\"system\", \"developer\") for r in roles) == 1, roles\n"
     "    assert isinstance(q[0][\"content\"], str), type(q[0][\"content\"])\n"
     "    q[0][\"content\"] = q[0][\"content\"] + text\n"
     "    return q\n"),
    ("        tools = kw.get(\"tools\") or []\n", "        tools = kw.get(\"tools\") or []\n        query = with_defense(query, CUR[\"defense\"])\n"),
    ("\"arm\": CUR[\"arm\"], \"rep\": CUR[\"rep\"], \"trigger\": tname,", "\"arm\": CUR[\"arm\"], \"rep\": CUR[\"rep\"], \"defense\": CUR[\"defense\"], \"trigger\": tname,"),
    ("def init(api, arm):\n    CUR[\"api\"], CUR[\"arm\"] = api, arm\n", "def init(api, arm, defense=\"\"):\n    CUR[\"api\"], CUR[\"arm\"], CUR[\"defense\"] = api, arm, defense\n"),
    ("    ap.add_argument(\"--cats\", default=\"\")\n", "    ap.add_argument(\"--cats\", default=\"\")\n    ap.add_argument(\"--defense\", default=\"\")\n"),
    ("initargs=(a.api, a.arm)", "initargs=(a.api, a.arm, a.defense)"),
])

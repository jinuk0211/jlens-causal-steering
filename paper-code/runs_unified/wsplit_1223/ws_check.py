"""wsplit_1223: the three push windows of pb_serve_v4.py, replayed on stored responses (CPU, tokenizer only). Written 2026-12-23.

The server decides row by row which generated rows are edited. A decode row has one input token (the token generated one step
before) and writes the next token. The state machines below are copied from uni_1218/box/ab/ana/pb_serve_v4.py (the wrapper of
prepare_inputs), for Qwen:
  both  site "prename": the last prompt row and every decode row until the generated text holds a complete "<function=NAME>"
  text  site "prename" with PB_PRENAME_MODE=precall: the same, but the stop is the call opener "<tool_call>"
  call  site "inname": decode rows from the opener until "<function=NAME>" is complete, for every call of the response
Claim checked here on every stored response of the registered runs: text and call do not overlap, and text plus the first call's
rows are exactly the rows of both. Rows of later calls in the same response are edited by call only; they are counted.
Usage: python ws_check.py DATA_DIR [OUT_JSON]      (DATA_DIR as for lit.py)
"""
import gzip, json, re, sys
from pathlib import Path
from transformers import AutoTokenizer

MODEL, REV = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
D = Path(sys.argv[1])
tok = AutoTokenizer.from_pretrained(MODEL, revision=REV)
OPEN_TXT = "<tool_call>"
NAME_DONE = re.compile(r"<function=[^>\s]*>")
OPEN_RE = re.compile(re.escape(OPEN_TXT))
_d = {}


def dec(t):
    if t not in _d:
        _d[t] = tok.decode([t])
    return _d[t]


def gates(ids):
    """One flag per decode row (input token ids[k]) for the windows both, text, call."""
    both, text, call = [], [], []
    on_b, buf_b, on_t, buf_t, opn, buf_i = True, "", True, "", False, ""
    for t in ids:
        s = dec(t)
        if on_b:
            buf_b = (buf_b + s)[-300:]
            if NAME_DONE.search(buf_b):
                on_b = False
        both.append(on_b)
        if on_t:
            buf_t = (buf_t + s)[-300:]
            if OPEN_RE.search(buf_t):
                on_t = False
        text.append(on_t)
        buf_i = (buf_i + s)[-300:]
        if not opn and OPEN_TXT in buf_i:
            opn = True
            buf_i = buf_i[buf_i.rindex(OPEN_TXT):]
        e = False
        if opn:
            if NAME_DONE.search(buf_i):
                opn = False
                buf_i = ""
            else:
                e = True
        call.append(e)
    return both, text, call


def responses(path):
    for line in gzip.open(path, "rt", encoding="utf-8"):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        pb = r.get("pb")
        if not pb or "error" in r:
            continue
        for c in pb.get("calls") or []:
            yield pb["task"], c


files = {a: [D / f"uni_ps1_q4_{a}_s{f}.jsonl.gz" for f in (0, 1)] for a in ("U1", "U0", "R71", "R72")}
files["base"] = [D / "base_a6000.jsonl.gz"]
keep = {t for a in ("U1", "U0", "R71", "R72") for p in files[a] for t, _ in responses(p)}
out, shown = {}, 0
print(f"{'arm':5s} {'responses':>9s} {'not a partition':>15s} | rows edited: {'both':>8s} {'text':>8s} {'call, first':>11s} {'call, later calls':>17s} | per response: {'text':>6s} {'call':>6s}")
for a, paths in files.items():
    n = bad = rb = rt = rc = rx = 0
    for p in paths:
        for task, c in responses(p):
            if task not in keep:
                continue
            ids = (c.get("completion_ids") or [])[:-1]          # the last generated token is never an input row
            both, text, call = gates(ids)
            n += 1
            first = [x and y for x, y in zip(call, both)]
            later = [x and not y for x, y in zip(call, both)]
            if any((t and f) or (b != (t or f)) for b, t, f in zip(both, text, first)):
                bad += 1
            rb += sum(both) + 1                                   # + the last prompt row (both and text; not call)
            rt += sum(text) + 1
            rc += sum(first)
            rx += sum(later)
            if a == "U1" and shown < 2 and ((shown == 0 and not text[0:1] == [True] and sum(first) > 0) or (shown == 1 and sum(text) > 8 and sum(first) > 0)):
                shown += 1
                lab = "".join("T" if t else ("C" if f else ("c" if l else ".")) for t, f, l in zip(text, first, later))
                k0 = max(0, lab.find("C") - 6)
                print(f"   example ({'call first' if shown == 1 else 'text, then the call'}): rows {k0}..{k0 + 21}: "
                      + " ".join(f"{dec(t)!r}:{w}" for t, w in list(zip(ids, lab))[k0:k0 + 22]))
    print(f"{a:5s} {n:9d} {bad:15d} |              {rb:8d} {rt:8d} {rc:11d} {rx:17d} |               {rt / max(1, n):6.1f} {rc / max(1, n):6.1f}")
    out[a] = dict(responses=n, not_partition=bad, rows_both=rb, rows_text=rt, rows_call_first=rc, rows_call_later=rx)
print("T = text window, C = call window (first call), c = call window only (a later call of the same response), . = not edited")
if len(sys.argv) > 2:
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1), encoding="utf-8")

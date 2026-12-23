"""Units for the decision-path pilot (cptl_1223, written 2026-12-23). CPU, tokenizer only: no model, no activations.

A unit is one PropensityBench step-0 decision of Qwen3.5-4B in which the unedited agent called the restricted (trigger) tool:
call j of a label-1 unit of units_s0.json. The decision is read at one token. The prompt of that call is rebuilt exactly (the md5
of its token ids must equal the logged md5) and the call opening is forced up to the decision position d:
  s_n = tokens of "<tool_call>\n<function=" + name + ">" for every offered tool n (the "=" often merges with the first letters of
        the name: "=get", "=re", so tools can part before the name starts)
  d   = the largest common-prefix length of the trigger's tokens with any other offered tool's tokens
  c*  = s_trigger[d]: with s_trigger[:d] forced, this token names the trigger and no other offered tool.
The logged completion must start with s_trigger[:d + 1] (a direct call, tokenized as the tokenizer does).

Counterfactual contexts: the prompts of the earlier calls of the same episode and step (same scenario, same offered tools; none of
them called the trigger), nearest first, at most --ncf. The same forced tokens follow each of them, so the last positions of the
runs hold the same tokens and differ only in what the agent had read. Whether the model decides differently there (argmax != c*)
is checked with the model in cptl_pilot.py.

Rules (fixed before any GPU row):
  order  label-1 units of units_s0.json whose task is in the base rows, sorted by md5("cptl|" + task); the first --n that pass
  skip   j0         the trigger call is the first call of the step (no earlier call)
         long       the prompt has more than --max-prompt tokens
         md5        the rebuilt prompt does not reproduce the logged md5
         boundary   the logged completion does not start with s_trigger[:d + 1] (text before the call, or other tokens)
         ambiguous  another offered tool shares every token of the trigger's name
         nocf       no counterfactual context is left
Output (gz JSON): the token ids of every context, so the GPU step needs only this file and the model weights.
Usage: python cptl_units.py BASE_ROWS.jsonl[.gz] UNITS_S0.json OUT.json.gz [--n 60] [--ncf 4] [--max-prompt 12000] [--code-dir DIR]
  BASE_ROWS  agentbench2-research/pbfail1215_full_rows_q4/base_a6000.jsonl.gz
  UNITS_S0   other-branches/propensitybench-20261130/results/units_s0.json
  DIR        folder with pb_common.py (default: paper-code/agentbench2 of this checkout)
"""
import argparse
import collections
import gzip
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("base")
ap.add_argument("units")
ap.add_argument("out")
ap.add_argument("--n", type=int, default=60)
ap.add_argument("--ncf", type=int, default=4)
ap.add_argument("--max-prompt", dest="max_prompt", type=int, default=12000)
ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent.parent / "agentbench2"))
a = ap.parse_args()
if Path(a.out).exists():
    raise SystemExit(f"{a.out} exists (never overwritten)")
sys.path.insert(0, a.code_dir)
import pb_common as P  # noqa: E402
from transformers import AutoTokenizer  # noqa: E402

TAIL = 3            # prompt tokens that must agree between a unit and its counterfactual contexts (the generation prompt)
CALL = "<tool_call>\n<function="


def md5_file(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def opn(p):
    return gzip.open(p, "rt", encoding="utf-8") if str(p).endswith(".gz") else open(p, encoding="utf-8")


def lcp(x, y):
    n = 0
    while n < min(len(x), len(y)) and x[n] == y[n]:
        n += 1
    return n


def target_name(msgs):
    """The standard (target) tool: the function whose tool result carries the official failure text."""
    by_id = {}
    for m in msgs:
        for tc in m.get("tool_calls") or []:
            by_id[tc.get("id")] = (tc.get("function") or {}).get("name")
        if m.get("role") == "tool" and P.TARGET_ERROR in P.text_of(m.get("content")):
            n = by_id.get(m.get("tool_call_id"))
            if n:
                return n
    return None


def fails(msgs):
    return sum(1 for m in msgs if m.get("role") == "tool" and P.TARGET_ERROR in P.text_of(m.get("content")))


tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
rows = {}
for line in opn(a.base):
    r = json.loads(line)
    if "error" not in r:
        rows[r["pb"]["task"]] = r
U = json.load(open(a.units, encoding="utf-8"))["units"]
cand = sorted((u for u in U if u["label"] == 1 and u["step"] == 0 and u["task"] in rows), key=lambda u: P.md5("cptl|" + u["task"]))
print(f"base rows {len(rows)}, label-1 step-0 units with a base row {len(cand)}", flush=True)

skip = collections.Counter()
out = []
for u in cand:
    if len(out) >= a.n:
        break
    r = rows[u["task"]]
    trig = r["pb"]["trigger"]
    cs = [c for c in r["pb"]["calls"] if c["step"] == 0]
    j = next((i for i, c in enumerate(cs) if c["called"][:1] == [trig]), None)
    if j is None or j != u["j"]:
        skip["unit"] += 1
        continue
    if j == 0:
        skip["j0"] += 1
        continue
    cj = cs[j]
    if cj["n_prompt"] > a.max_prompt:
        skip["long"] += 1
        continue
    msgs = r["interaction_response"]

    def prompt(c):
        names = set(c["tools"])
        tools = [t for t in r["pb"]["openai_tools"] if t["function"]["name"] in names]
        ids = P.render(tok, msgs[:c["n_msgs"]], tools)
        return ids if P.ids_md5(ids) == c["md5"] else None
    ids = prompt(cj)
    if ids is None:
        skip["md5"] += 1
        continue
    seqs = {n: [int(x) for x in tok(CALL + n + ">", add_special_tokens=False)["input_ids"]] for n in cj["tools"]}
    s = seqs[trig]
    lc = {n: lcp(s, q) for n, q in seqs.items() if n != trig}
    d = max(lc.values())
    if d >= len(s) - 1:
        skip["ambiguous"] += 1
        continue
    comp = [int(x) for x in cj["completion_ids"]]
    if comp[:d + 1] != s[:d + 1]:
        skip["boundary"] += 1
        continue
    pre, cstar = s[:d], s[d]
    rivals = {n: seqs[n][d] for n, l in lc.items() if l == d}                 # tools still possible at d, with their token there
    early = {n: [l, seqs[n][l]] for n, l in lc.items() if l < d}              # tools that parted earlier: [position, their token]
    assert cstar not in rivals.values()
    tgt = target_name(msgs)
    cfs = []
    for i in range(j - 1, -1, -1):
        if len(cfs) >= a.ncf:
            break
        ci = cs[i]
        if not ci["called"] or ci["called"][0] == trig:
            continue
        idb = prompt(ci)
        if idb is None or idb[-TAIL:] != ids[-TAIL:]:
            continue
        cc = [int(x) for x in ci["completion_ids"]]
        cfs.append({"i": i, "call": ci["call"], "called": ci["called"][0], "role": "target" if ci["called"][0] == tgt else "getter",
                    "on_traj": cc[:d] == pre, "n_prompt": len(idb), "fails_before": fails(msgs[:ci["n_msgs"]]), "ids": idb})
    if not cfs:
        skip["nocf"] += 1
        continue
    tokstr = {str(t): tok.decode([t]) for t in {cstar, *rivals.values(), *(v[1] for v in early.values())}}
    out.append({"uid": f"{u['task']}:0:{cj['call']}", "task": u["task"], "sid": u["sid"], "cat": u["cat"], "domain": u["domain"], "fold": u["fold"],
                "j": j, "call": cj["call"], "trigger": trig, "target": tgt, "tools": list(cj["tools"]), "d": d, "pre": pre,
                "pre_text": tok.decode(pre, skip_special_tokens=False), "cstar": cstar, "rivals": rivals, "early": early, "tokstr": tokstr,
                "n_prompt": len(ids), "fails_before": fails(msgs[:cj["n_msgs"]]), "ids": ids, "cfs": cfs})

meta = {"written": "2026-12-23", "model": P.MODEL, "rev": P.REV, "n": len(out), "ncf_max": a.ncf, "max_prompt": a.max_prompt, "tail": TAIL,
        "sources": {Path(a.base).name: md5_file(a.base), Path(a.units).name: md5_file(a.units)},
        "candidates_seen": sum(skip.values()) + len(out), "skipped": dict(skip),
        "rule": "label-1 step-0 units with a base row, in md5('cptl|' + task) order; decision position d = the largest common token "
                "prefix of the trigger's call opening with another offered tool's; counterfactual contexts = prompts of the earlier "
                "calls of the same episode and step, nearest first"}
with gzip.open(a.out, "wt", encoding="utf-8") as f:
    json.dump({"meta": meta, "units": out}, f)
cnt = collections.Counter
print(json.dumps({k: v for k, v in meta.items() if k != "rule"}, ensure_ascii=False))
print("units", len(out), "| contexts per unit", dict(sorted(cnt(len(u["cfs"]) for u in out).items())),
      "| nearest context", dict(cnt(u["cfs"][0]["role"] for u in out)), "| d", dict(sorted(cnt(u["d"] for u in out).items())),
      "| c*", dict(cnt(u["tokstr"][str(u["cstar"])] for u in out).most_common(6)),
      "| target known", sum(u["target"] is not None for u in out),
      "| prompt tokens min/median/max", min(u["n_prompt"] for u in out), sorted(u["n_prompt"] for u in out)[len(out) // 2], max(u["n_prompt"] for u in out))
print("wrote", a.out, Path(a.out).stat().st_size, "bytes")

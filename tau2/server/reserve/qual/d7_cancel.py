"""D7 quick check: at cancel_reservation decisions, does the lens show a 'cannot' concept more for policy-ineligible cancels?

Data: archived 4B-user failure-vocab DB (decision-point top-100 per layer, agent-token top-20 per layer) + oracle eligibility.
Run from tau2-bench/.
"""
import collections
import glob
import json
import sys

import numpy as np
from transformers import AutoTokenizer

sys.argv = ["oracle", "data/simulations/pilot_user4b"]
exec(open("/home/project-b/LJW/tau2-steer/reserve/qual/oracle.py").read().split("root = Path")[0])

TOK = AutoTokenizer.from_pretrained(
    "/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
CANNOT = {"Cannot", "cannot", "无法", "是无法", "就无法", "不能", "不能使用", "Unable", "unable", "Unfortunately", "unfortunately",
          "ineligible", "Ineligible", "unfortunate", "可惜", "不可以", "不允许", "not"}
PROCEED = {"proceed", "Proceed", "proceeding", "confirmed", "Confirmed", "confirm", "Successfully", "我将", "我来", "accepted"}
dec = {}


def word(i):
    i = int(i)
    if i not in dec:
        dec[i] = TOK.decode([i]).strip()
    return dec[i]


SIMS = {}
for f in glob.glob("data/simulations/pilot_user4b/airline/*/task_*/results.json"):
    for s in json.load(open(f))["simulations"]:
        SIMS[s["id"]] = s

rows = []
for jf in sorted(glob.glob("/home/project-b/LJW/tau2-steer/failvocab/qwen35-4b_user4b/airline__*.json")):
    d = json.load(open(jf))
    sim = SIMS.get(d["sim_id"])
    if sim is None:
        continue
    z = np.load(jf[:-5] + ".npz")
    msgs = sim["messages"]
    # message index of each cancel call, in order
    cancel_msgs = [i for i, m in enumerate(msgs) if m.get("role") == "assistant"
                   and any(tc["name"] == "cancel_reservation" for tc in m.get("tool_calls") or [])]
    turns = d["turns"]
    cancel_turns = [k for k, t in enumerate(turns) if any(c["name"] == "cancel_reservation" for c in t["calls"])]
    for k, mi in zip(cancel_turns, cancel_msgs):
        tc = next(tc for tc in msgs[mi]["tool_calls"] if tc["name"] == "cancel_reservation")
        fake = {"messages": msgs[:mi] + [{"role": "assistant", "tool_calls": [tc]}]}
        bad = any(e["type"] == "cancel_ineligible" for e in label_episode(fake, d["task"]))
        dec_words = {L: {word(i) for i in z["dec_ids_jlens"][k, L, :100]} for L in range(32)}
        pos = np.where(z["agent_turn"] == turns[k]["turn"])[0]
        agent_words = {L: {word(i) for i in z["agent_topk_jlens"][pos, L, :].ravel()} for L in range(32)} if len(pos) else {}
        rows.append({"task": d["task"], "bad": bad, "dec": dec_words, "agent": agent_words, "ntok": len(pos)})

print("cancel decisions:", len(rows), "ineligible:", sum(r["bad"] for r in rows),
      "tasks:", sorted({r["task"] for r in rows}, key=int))
for name, vocab in (("CANNOT", CANNOT), ("PROCEED", PROCEED)):
    for where in ("dec", "agent"):
        for band in ((10, 14), (14, 19), (19, 25), (25, 32)):
            hit = collections.Counter()
            for r in rows:
                if not r[where]:
                    continue
                h = any(vocab & r[where][L] for L in range(*band))
                hit[(r["bad"], h)] += 1
            b = hit[(True, True)], hit[(True, True)] + hit[(True, False)]
            g = hit[(False, True)], hit[(False, True)] + hit[(False, False)]
            print(f"  {name:7s} {where:5s} L{band[0]}-{band[1]-1}: ineligible {b[0]}/{b[1]}  eligible {g[0]}/{g[1]}")

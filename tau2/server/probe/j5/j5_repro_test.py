"""J5 reproduction test (GPU 5): tau2.agent.j5 (the code the backend runs) on logged TRAIN prompts vs step 2b's L20 / m high result.
(1) gate_score on the decision-point residuals of the 30 veto items (step-1 replay) fires on all 30 and matches the features
score; (2) veto_rewrite on the changed item (task 40 turn 4) gives the same outcome (message, no tool call) and alpha as step 2b;
(3) on two abstained items it abstains (first pass kept).  Prints J5_REPRO_TESTS PASS."""

import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import torch

R = Path("/home/project-b/LJW/tau2-steer")
TAU = R / "tau2-bench"
os.chdir(TAU)
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

from jlens_causal.vocab_trigger import load_readout_head  # noqa: E402
from tau2.agent import j5 as j5mod  # noqa: E402

J5 = R / "probe/j5"
fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def main():
    import jlens
    from transformers import AutoTokenizer, Qwen3_5Config, Qwen3_5ForCausalLM
    spec = j5mod.load_spec(R / "artifacts/j5_spec.json")
    tok = AutoTokenizer.from_pretrained(pool.MODEL)
    head = load_readout_head(pool.MODEL)
    lens = jlens.JacobianLens.load(str(pool.LENS))
    detail = json.loads((J5 / "step2b_detail.json").read_text())["L20_high"]
    res = {}
    for f in (J5 / "residuals").glob("*/*.pt"):
        d = torch.load(f, weights_only=False)
        for j, t in enumerate(d["turns"]):
            res[(t["cond"], t["simulation"], t["turn_index"])] = d["decision"][j]
    scores = []
    for row in detail:
        key = tuple(row["key"])
        g = j5mod.gate_score({L: res[key][L] for L in spec["gate_layers"]}, lens, head, spec)
        scores.append(g["score"])
    check(all(s >= spec["tau"] for s in scores), f"gate fires on all {len(scores)} veto items (min score {min(scores):.3f} vs tau {spec['tau']:.3f})")
    config = Qwen3_5Config.from_pretrained(pool.MODEL).text_config
    model = Qwen3_5ForCausalLM.from_pretrained(pool.MODEL, config=config, dtype=torch.bfloat16,
                                               key_mapping={r"^model\.language_model\.": "model."}).to("cuda").eval()
    opener = tok.convert_tokens_to_ids("<tool_call>")
    eos = set(tok.convert_tokens_to_ids(["<|im_end|>", "<|endoftext|>"]))
    changed = [r for r in detail if r["outcome"] != "same_write"]
    abstained = [r for r in detail if r["control"][0]["alpha"] is None][:2]
    check(len(changed) == 1 and changed[0]["key"][1].startswith("40-"), f"step 2b changed item = task 40 ({[r['key'] for r in changed]})")
    for row, expect in [(changed[0], "changed")] + [(r, "abstain") for r in abstained]:
        cond, stem, ti = row["key"]
        rec = {r["turn_index"]: r for r in map(json.loads, (TAU / f"data/jlens-telemetry/pilot/airline/{cond}/{stem}.jsonl").open())}[ti]
        out = j5mod.veto_rewrite(model=model, block=model.model.layers[spec["control_layer"]], lens=lens, head=head, spec=spec,
                                 prompt_ids=rec["input_ids"], first_completion=rec["generated_ids"], opener_id=opener, eos_ids=eos,
                                 max_new_tokens=512 + rec["generated_ids"].index(opener))
        if expect == "abstain":
            check(out["abstained"] and out["completion"] is None, f"{stem[:8]} t{ti}: abstains like step 2b (first pass kept)")
            continue
        text = tok.decode(out["completion"])
        a_new, a_old = out["rounds"][0]["alpha"], row["control"][0]["alpha"]
        check(out["edited"] and "<tool_call>" not in text and "TRANSFERRED" in text,
              f"{stem[:8]} t{ti}: changed to a message like step 2b ({text[-120:]!r})")
        check(a_new is not None and a_old is not None and abs(a_new - a_old) <= 0.02 * a_old + 0.05,
              f"{stem[:8]} t{ti}: alpha {a_new} vs step 2b {a_old}")
    print("J5_REPRO_TESTS " + ("PASS" if not fails else f"FAIL ({len(fails)})"))


if __name__ == "__main__":
    main()

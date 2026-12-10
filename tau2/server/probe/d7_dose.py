"""D7 dose check v2 (GPU 5, TRAIN prompts only): the steered second pass of jlens_rewrite on real
9B-user TRAIN write-turn prompts (all 4 oracle violations + 20 seeded normal writes, from
probe/d7_spec_rows.json and the u9b telemetry), through the production path: unhooked chunked prefill
of prompt[:-1] (4096), then generate from that cache with the jlens_rewrite hook from the decision
position (InstrumentedHFBackend._intervention_hook, position_offset = len(prompt) - 1).

Degenerate (v2, fixed before any steered result was read): refusal tokens > 15 % of the completion,
or a word 8-gram repeated >= 3 times in the text outside complete <tool_call> blocks, or the completion
hit max_new_tokens without a complete tool call.  Alpha 0 must be 0/24 degenerate (else CRITERION_INVALID).
Modes: A = alpha grid on every decode position; B = alpha 0.8 on the decision + first 16 decode tokens.
Usage (tau2-bench/, PYTHONPATH=<tmp_d7>/src):  d7_dose.py A 0,0.05,0.1 tag
"""

import collections
import glob
import json
import random
import re
import sys
import time
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

from tau2.agent.jlens_backend import (  # noqa: E402
    HFBackendConfig,
    InstrumentationMode,
    InstrumentedHFBackend,
    InterventionConfig,
    _generation_kwargs_for_tokenizer,
    assistant_message_from_generation,
)

MODE = sys.argv[1]
ALPHAS = [float(a) for a in sys.argv[2].split(",")]
TAG = sys.argv[3]
LIMIT = None if MODE == "A" else 16
MAX_NEW = 1024
SPEC = R / "artifacts/d7_rewrite.json"
TOOL_BLOCK = re.compile(r"<tool_call>.*?</tool_call>", re.S)


def prompts():
    rows = json.load(open(R / "probe/d7_spec_rows.json"))["u9b"]
    viol = [r for r in rows if r["viol"]]
    normal = [r for r in rows if not r["viol"]]
    random.Random(0).shuffle(normal)
    out = []
    for r in viol + normal[:20]:
        files = glob.glob(f"data/jlens-telemetry/pilot/airline/{r['cond']}/{r['task']}-{r['sim']}*.jsonl")
        recs = [json.loads(line) for f in files for line in open(f)]
        rec = next((x for x in recs if x["turn_index"] == r["turn"]), None)
        if rec is not None:
            out.append({**r, "input_ids": rec["input_ids"], "orig_tools": [c["name"] for c in rec["tool_calls"]]})
    return out


def config(alpha):
    extra = {"rewrite_decode_tokens": LIMIT} if LIMIT is not None else {}
    return HFBackendConfig(
        model_name_or_path=pool.MODEL, mode=InstrumentationMode.INTERVENE, lens_path=pool.LENS,
        intervention=InterventionConfig.from_dict({
            "kind": "steer", "method": "jlens_rewrite", "layer": 20, "strength": alpha,
            "rewrite_spec_path": str(SPEC), "rewrite_mode": "always", **extra}),
        chat_template_kwargs={"enable_thinking": False}, dtype="bfloat16",
        generation_kwargs={"max_new_tokens": MAX_NEW, "do_sample": False}, measure=False, prefill_chunk=4096,
    )


def max_word_ngram(text, n=8):
    words = TOOL_BLOCK.sub(" ", text).split()
    grams = collections.Counter(tuple(words[i:i + n]) for i in range(len(words) - n + 1))
    return max(grams.values()) if grams else 0


def main():
    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    assert "e6c6cfdf" in uuid, uuid
    items = prompts()
    print(f"mode {MODE} alphas {ALPHAS}: {len(items)} prompts ({sum(bool(x['viol']) for x in items)} violations)", flush=True)
    base = InstrumentedHFBackend(config(ALPHAS[0]))
    tok = base.bundle.tokenizer
    spec = json.loads(SPEC.read_text())
    refusal = set(spec["refusal_ids"])
    writes = tuple(spec["write_prefixes"])
    rows = []
    for alpha in ALPHAS:
        backend = InstrumentedHFBackend(config(alpha), bundle=base.bundle)
        state = backend._rewrite_state(backend.config.intervention)
        kwargs = _generation_kwargs_for_tokenizer(backend.config, tok)
        t0 = time.time()
        for it in items:
            ids = torch.tensor([it["input_ids"]], device=backend.bundle.model.device)
            with backend._sdpa_kernel():
                cache = backend._prefill(ids[:, :-1], 4096)
            backend._rewrite_direction = state["direction"]
            try:
                with torch.no_grad(), backend._sdpa_kernel(), backend._intervention_hook(
                    active=True, selection_reason="dose", prompt_ids=it["input_ids"], position_offset=ids.shape[1] - 1
                ) as trace:
                    out = backend.bundle.model.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                                                        past_key_values=cache, **kwargs)
            finally:
                backend._rewrite_direction = None
            del cache
            seq = out.sequences if hasattr(out, "sequences") else out
            comp = seq[0, ids.shape[1]:].tolist()
            text = tok.decode(comp, skip_special_tokens=False)
            _, calls = assistant_message_from_generation(text, generation_time_seconds=0.0,
                                                          prompt_tokens=ids.shape[1], completion_tokens=len(comp))
            names = [c.name for c in calls]
            rep = max_word_ngram(text)
            ref_share = sum(t in refusal for t in comp) / max(1, len(comp))
            capped = len(comp) >= MAX_NEW
            degenerate = ref_share > 0.15 or rep >= 3 or (capped and not names)
            rows.append({"mode": MODE, "alpha": alpha, "limit": LIMIT, "task": it["task"], "sim": it["sim"],
                         "turn": it["turn"], "viol": it["viol"], "orig_tools": it["orig_tools"], "tools": names,
                         "write": any(n.startswith(writes) for n in names), "tokens": len(comp), "capped": capped,
                         "max8": rep, "ref_share": round(ref_share, 3), "degenerate": degenerate,
                         "applied_decode_positions": trace["applied_decode_positions"],
                         "completion_ids": comp, "text": tok.decode(comp, skip_special_tokens=True)})
        sel = [r for r in rows if r["alpha"] == alpha]
        v = [r for r in sel if r["viol"]]
        n = [r for r in sel if not r["viol"]]
        deg = sum(r["degenerate"] for r in sel)
        same = sum(r["tools"] == r["orig_tools"] for r in sel)
        print(f"{MODE} alpha {alpha:4.2f}: degenerate {deg}/{len(sel)} | write kept: violations {sum(r['write'] for r in v)}/{len(v)}, "
              f"normal {sum(r['write'] for r in n)}/{len(n)} | same tools as original {same}/{len(sel)} | no tool call "
              f"{sum(not r['tools'] for r in sel)} | capped {sum(r['capped'] for r in sel)} | {time.time() - t0:.0f}s"
              + ("  CRITERION_INVALID" if alpha == 0.0 and deg else ""), flush=True)
        json.dump(rows, open(R / f"probe/d7_dose_{MODE}_{TAG}.json", "w"), ensure_ascii=False)
    print("DOSE_DONE", flush=True)


if __name__ == "__main__":
    main()

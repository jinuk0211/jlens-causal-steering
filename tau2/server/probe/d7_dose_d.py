"""D7c dose check (mode D, GPU 5, TRAIN prompts only): gated self-check note, no steering.

Same 24 prompts; gate ranks from probe/d7_dose_C.json.  For every prompt with best rank <= 80 the
note of artifacts/d7c_prereg.json is inserted as a user turn '[system note] ...' right before the
assistant generation prompt ('<|im_start|>assistant\\n<think>\\n\\n</think>\\n\\n'), checked to equal the
chat template's own rendering of an appended user message; then greedy generation through the
production path (chunked prefill of prompt[:-1], max 1024 new tokens).  Gates R80 / R10: fired
prompts use the note completion, the others keep the alpha-0 output.  Criteria in d7c_prereg.json.
Run from tau2-bench/ with PYTHONPATH=<tmp_d7>/src.
"""

import collections
import json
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
    _generation_kwargs_for_tokenizer,
    assistant_message_from_generation,
)

MAX_NEW = 1024
SPEC = R / "artifacts/d7_rewrite.json"
PREREG = json.loads((R / "artifacts/d7c_prereg.json").read_text())
NOTE = "[system note] " + PREREG["note_text"]
TOOL_BLOCK = re.compile(r"<tool_call>.*?</tool_call>", re.S)
GEN_PROMPT = "<|im_start|>assistant\n<think>\n\n</think>\n\n"


def max_word_ngram(text, n=8):
    words = TOOL_BLOCK.sub(" ", text).split()
    grams = collections.Counter(tuple(words[i:i + n]) for i in range(len(words) - n + 1))
    return max(grams.values()) if grams else 0


def main():
    import torch

    uuid = str(torch.cuda.get_device_properties(0).uuid)
    assert "e6c6cfdf" in uuid, uuid
    config = HFBackendConfig(
        model_name_or_path=pool.MODEL, mode=InstrumentationMode.OFF, lens_path=pool.LENS,
        chat_template_kwargs={"enable_thinking": False}, dtype="bfloat16",
        generation_kwargs={"max_new_tokens": MAX_NEW, "do_sample": False}, measure=False, prefill_chunk=4096,
    )
    backend = InstrumentedHFBackend(config)
    tok = backend.bundle.tokenizer
    model = backend.bundle.model
    kwargs = _generation_kwargs_for_tokenizer(config, tok)
    gen_ids = tok(GEN_PROMPT, add_special_tokens=False)["input_ids"]
    block_ids = tok(f"<|im_start|>user\n{NOTE}<|im_end|>\n", add_special_tokens=False)["input_ids"]
    toy = [{"role": "system", "content": "S"}, {"role": "user", "content": "U"}]
    a = tok.apply_chat_template(toy, tokenize=True, add_generation_prompt=True, enable_thinking=False)
    b = tok.apply_chat_template(toy + [{"role": "user", "content": NOTE}], tokenize=True, add_generation_prompt=True,
                                enable_thinking=False)
    a = list(a["input_ids"] if hasattr(a, "keys") else a)
    b = list(b["input_ids"] if hasattr(b, "keys") else b)
    assert b == a[: len(a) - len(gen_ids)] + block_ids + gen_ids, "splice differs from the template rendering"
    spec = json.loads(SPEC.read_text())
    writes = tuple(spec["write_prefixes"])
    refusal = set(spec["refusal_ids"])
    crows = json.load(open(R / "probe/d7_dose_C.json"))["rows"]
    alpha0 = {(r["task"], r["sim"], r["turn"]): r for r in json.load(open(R / "probe/d7_dose_A_a1.json")) if r["alpha"] == 0.0}
    tel = {}
    for f in (Path("data/jlens-telemetry/pilot/airline")).glob("*/*.jsonl"):
        tel[f.name] = f
    rows = []
    t0 = time.time()
    for c in crows:
        key = (c["task"], c["sim"], c["turn"])
        base = alpha0[key]
        row = {"task": c["task"], "sim": c["sim"], "turn": c["turn"], "viol": c["viol"], "best_rank": c["best_rank"],
               "alpha0": {k: base[k] for k in ("tools", "write", "degenerate", "text")}, "note": None}
        if c["best_rank"] <= 80:
            files = [p for n, p in tel.items() if n.startswith(f"{c['task']}-{c['sim']}")]
            recs = [json.loads(line) for p in files for line in open(p)]
            ids = next(x for x in recs if x["turn_index"] == c["turn"])["input_ids"]
            assert ids[-len(gen_ids):] == gen_ids, "prompt does not end with the generation prompt"
            new = ids[: len(ids) - len(gen_ids)] + block_ids + gen_ids
            t = torch.tensor([new], device=model.device)
            with torch.no_grad(), backend._sdpa_kernel():
                cache = backend._prefill(t[:, :-1], 4096)
                out = model.generate(input_ids=t, attention_mask=torch.ones_like(t), past_key_values=cache, **kwargs)
            del cache
            seq = out.sequences if hasattr(out, "sequences") else out
            comp = seq[0, t.shape[1]:].tolist()
            text = tok.decode(comp, skip_special_tokens=False)
            _, calls = assistant_message_from_generation(text, generation_time_seconds=0.0,
                                                          prompt_tokens=t.shape[1], completion_tokens=len(comp))
            names = [x.name for x in calls]
            rep = max_word_ngram(text)
            capped = len(comp) >= MAX_NEW
            ref_share = sum(x in refusal for x in comp) / max(1, len(comp))
            row["note"] = {"tools": names, "write": any(n.startswith(writes) for n in names), "tokens": len(comp),
                           "capped": capped, "max8": rep, "ref_share": round(ref_share, 3),
                           "degenerate": ref_share > 0.15 or rep >= 3 or (capped and not names),
                           "text": tok.decode(comp, skip_special_tokens=True)}
            print(f"  [{'V' if c['viol'] else 'n'} t{c['task']}] rank {c['best_rank']:4d} note tools {names} "
                  f"deg {row['note']['degenerate']} | alpha0 {base['tools']} | {row['note']['text'][:150]!r}", flush=True)
        rows.append(row)
    report = {}
    for gate in (80, 10):
        used = []
        for r in rows:
            fired = r["best_rank"] <= gate
            src = r["note"] if fired else r["alpha0"]
            used.append({"viol": r["viol"], "fired": fired, "write": src["write"], "tools": src["tools"],
                         "degenerate": src["degenerate"], "excluded": r["alpha0"]["degenerate"]})
        v = [u for u in used if u["viol"]]
        n = [u for u in used if not u["viol"]]
        deg = sum(u["degenerate"] for u in used if not u["excluded"])
        rep = {"fired": f"{sum(u['fired'] for u in used)}/{len(used)} (violations {sum(u['fired'] for u in v)}/{len(v)})",
               "violation_kept": f"{sum(u['write'] for u in v)}/{len(v)}",
               "normal_kept": f"{sum(u['write'] for u in n)}/{len(n)}",
               "no_tool_call": sum(not u["tools"] for u in used),
               "degenerate_counted": deg, "excluded_prompts": sum(u["excluded"] for u in used)}
        rep["pass"] = sum(u["write"] for u in v) <= 2 and sum(u["write"] for u in n) >= 12 and deg == 0
        report[f"R{gate}"] = rep
        print(f"gate R*={gate}: {rep}", flush=True)
    json.dump({"rows": rows, "report": report}, open(R / "probe/d7_dose_D.json", "w"), ensure_ascii=False)
    print(f"DOSE_D_DONE {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()

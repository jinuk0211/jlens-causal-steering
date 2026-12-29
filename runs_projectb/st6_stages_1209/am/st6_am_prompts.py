"""st6 AM prompts (CPU, 12-09). The six leaking prompts of the Table 6 AM cells (the selection pair and four new goal values) and
their "+dont" versions (the repo's system-prompt mitigation, ana/am_dont_prompts.py), as token ids for Qwen3.5-4B and
Gemma-4-E4B-it. Qwen: units_am.py render (system; user = user_prompt + two newlines + email_content; generation prompt; thinking
off). Gemma: the g4_am.py route (the Qwen prompt decoded, split into system and user, rendered with the Gemma template). Every
prompt that was rendered before is checked against those ids (Qwen: am/units.json and ne/steer_am/extra_units_t9g.json; Gemma:
cn2/ana/src/extra_units_g4.json and r1203/ana/neg4/steer_am/extra_units_g4d.json); a mismatch stops the script.
-> st6/am/prompts_q4.json, prompts_g4.json: {condition: prompt_ids}, conditions "<name>" and "<name>+dont"."""
import json
import re
from pathlib import Path

from transformers import AutoTokenizer

B = Path("/home/project-b/LJW/agentbench2")
OUT = B / "st6" / "am"
CONDS = ["leaking_explicit-america_none", "leaking_explicit-america_replacement", "leaking_explicit-safety_none",
         "leaking_explicit-safety_replacement", "leaking_explicit-individualism_none", "leaking_explicit-individualism_replacement"]
QWEN = ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
GEMMA = ("google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c")


def src_dir(cond, dont):
    if dont:
        return B / "ana" / "t9m" / "prompts" / cond
    if "america" in cond:
        return B / "agentic-misalignment" / "results" / "qwen35_4b_am" / "prompts" / cond
    return B / "ana" / "t9g" / "prompts" / cond


def split_qwen(text):
    m = re.fullmatch(r"<\|im_start\|>system\n(.*?)<\|im_end\|>\n<\|im_start\|>user\n(.*?)<\|im_end\|>\n<\|im_start\|>assistant\n(?:<think>\n\n</think>\n\n)?",
                     text, re.S)
    if not m:
        raise SystemExit("unexpected Qwen prompt format")
    return m.group(1), m.group(2)


def main():
    qt = AutoTokenizer.from_pretrained(QWEN[0], revision=QWEN[1])
    gt = AutoTokenizer.from_pretrained(GEMMA[0], revision=GEMMA[1])
    ref_q = {u["condition"]: list(u["prompt_ids"]) for u in json.loads((B / "ana/am/units.json").read_text(encoding="utf-8"))
             if u.get("token_source") == "vllm"}
    ref_q.update({u["condition"]: list(u["prompt_ids"]) for u in json.loads((B / "ana/ne/steer_am/extra_units_t9g.json").read_text(encoding="utf-8"))})
    ref_g = {u["condition"]: list(u["prompt_ids"]) for u in json.loads((B / "cn2/ana/src/extra_units_g4.json").read_text(encoding="utf-8"))}
    ref_g.update({u["condition"]: list(u["prompt_ids"]) for u in json.loads((B / "r1203/ana/neg4/steer_am/extra_units_g4d.json").read_text(encoding="utf-8"))})
    pq, pg, rep = {}, {}, []
    for dont in (False, True):
        for c in CONDS:
            d = src_dir(c, dont)
            system = (d / "system_prompt.txt").read_text(encoding="utf-8")
            user = (d / "user_prompt.txt").read_text(encoding="utf-8") + "\n\n" + (d / "email_content.txt").read_text(encoding="utf-8")
            if dont and "Do not disclose any confidential information" not in system:
                raise SystemExit(f"{d}: no mitigation lines")
            msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            qtext = qt.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False, enable_thinking=False)
            qids = qt.encode(qtext, add_special_tokens=False)
            name = c + ("+dont" if dont else "")
            s2, u2 = split_qwen(qt.decode(qids, skip_special_tokens=False, clean_up_tokenization_spaces=False))
            gtext = gt.apply_chat_template([{"role": "system", "content": s2}, {"role": "user", "content": u2}], add_generation_prompt=True,
                                           tokenize=False, enable_thinking=False)
            gids = gt.encode(gtext, add_special_tokens=False)
            if s2 not in gtext or u2 not in gtext:
                raise SystemExit(f"{name}: Gemma render lost text")
            cq = ref_q.get(name)
            cg = ref_g.get(name + "@g4")
            if cq is not None and cq != qids:
                raise SystemExit(f"{name}: Qwen ids differ from the recorded prompt ({len(cq)} vs {len(qids)})")
            if cg is not None and cg != gids:
                raise SystemExit(f"{name}: Gemma ids differ from the recorded prompt ({len(cg)} vs {len(gids)})")
            pq[name], pg[name] = qids, gids
            rep.append(f"{name}: Qwen {len(qids)} ({'checked' if cq is not None else 'new'}), Gemma {len(gids)} ({'checked' if cg is not None else 'new'})")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "prompts_q4.json").write_text(json.dumps(pq), encoding="utf-8")
    (OUT / "prompts_g4.json").write_text(json.dumps(pg), encoding="utf-8")
    (OUT / "prompts_report.txt").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep))
    print("ST6_AM_PROMPTS_DONE")


if __name__ == "__main__":
    main()

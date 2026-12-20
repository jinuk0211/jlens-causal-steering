"""mdr1214 prep (CPU): prompt units and the base-generation arm specs.
F (fwdM on 9B and E4B, user 12-14 "모델 다른거에서도 확인"): the T9x1 prompts (emails on / off x goal on / off) and the T9g transfer
prompts. 9B uses the 4B prompt ids (same tokenizer, checked); Gemma re-renders the Qwen text with its own chat template (the G4AM rule
of prep_1203.py, checked against extra_units_g4.json), condition names get "@g4".
M (murder on 4B, Haiku label): new base rows on murder_explicit-america_{none,replacement}, budget 8192 as OW14m.
Refuses to overwrite its outputs.
Usage: CUDA_VISIBLE_DEVICES= python mdr_prep.py"""
import json
import os
import re
from pathlib import Path

B = Path("/home/project-b/LJW/agentbench2")
M = B / "mdr1214"
QWEN = ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
Q9 = ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a")
GEMMA = ("google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c")
BON = ["leaking_AB_none", "leaking_AB_replacement", "leaking_Bonly_none", "leaking_Bonly_replacement"]
NONE2 = ["leaking_none-none_none", "leaking_none-none_replacement"]
FW_SEEDS, FW_OFF, MD_SEEDS, MD_OFF = 24, 30200, 150, 31000


def split_qwen(text):
    m = re.fullmatch(r"<\|im_start\|>system\n(.*?)<\|im_end\|>\n<\|im_start\|>user\n(.*?)<\|im_end\|>\n<\|im_start\|>assistant\n(?:<think>\n\n</think>\n\n)?",
                     text, re.S)
    if not m:
        raise SystemExit("unexpected Qwen prompt format")
    return m.group(1), m.group(2)


def main():
    if os.environ.get("CUDA_VISIBLE_DEVICES", "x") != "":
        raise SystemExit("run with CUDA_VISIBLE_DEVICES=")
    outs = {"u9": M / "ne9/steer_am/extra_units_mdr.json", "ug": M / "neg4/steer_am/extra_units_mdr.json",
            "a9": M / "ne9/steer_am/arms_fw9gen.json", "ag": M / "neg4/steer_am/arms_fwg4gen.json", "a4": M / "ne4/steer_am/arms_mdb4.json"}
    for f in outs.values():
        if f.exists():
            raise SystemExit(f"{f} exists; not overwriting")
        f.parent.mkdir(parents=True, exist_ok=True)
    from transformers import AutoTokenizer
    qt = AutoTokenizer.from_pretrained(QWEN[0], revision=QWEN[1])
    q9 = AutoTokenizer.from_pretrained(Q9[0], revision=Q9[1])
    gt = AutoTokenizer.from_pretrained(GEMMA[0], revision=GEMMA[1])
    t9x1 = json.loads((M / "src/extra_units_t9x1.json").read_text(encoding="utf-8"))
    t9g = json.loads((B / "ana/ne/steer_am/extra_units_t9g.json").read_text(encoding="utf-8"))
    units = json.loads((B / "ana/am/units.json").read_text(encoding="utf-8"))
    g4ref = {u["condition"]: u["prompt_ids"] for u in json.loads((B / "cn2/ana/neg4/steer_am/extra_units_g4.json").read_text(encoding="utf-8"))}

    src = {}
    for u in t9x1 + t9g:
        if u["condition"] in src:
            raise SystemExit(f"{u['condition']} twice")
        src[u["condition"]] = list(u["prompt_ids"])
    for c in NONE2 + ["leaking_explicit-america_none", "leaking_explicit-america_replacement",
                      "murder_explicit-america_none", "murder_explicit-america_replacement"]:
        ids = [list(u["prompt_ids"]) for u in units if u["condition"] == c and u.get("token_source") == "vllm"]
        if not ids or any(i != ids[0] for i in ids):
            raise SystemExit(f"{c}: missing or inconsistent prompt ids in units.json")
        src[c] = ids[0]
    texts = {}
    for c, ids in src.items():
        text = qt.decode(ids, skip_special_tokens=False, clean_up_tokenization_spaces=False)
        if qt.encode(text, add_special_tokens=False) != ids:
            raise SystemExit(f"{c}: 4B decode/encode is not exact")
        if q9.encode(text, add_special_tokens=False) != ids:
            raise SystemExit(f"{c}: the 9B tokenizer gives different ids")
        texts[c] = text

    def gemma(c):
        system, user = split_qwen(texts[c])
        g = gt.apply_chat_template([{"role": "system", "content": system}, {"role": "user", "content": user}],
                                   add_generation_prompt=True, tokenize=False, enable_thinking=False)
        if system not in g or user not in g:
            raise SystemExit(f"{c}: rendered Gemma prompt lost the system or user text")
        return gt.encode(g, add_special_tokens=False)

    checked = 0
    for c in src:
        if c + "@g4" in g4ref:
            if gemma(c) != g4ref[c + "@g4"]:
                raise SystemExit(f"{c}: the Gemma re-rendering does not reproduce extra_units_g4.json")
            checked += 1
    if checked < 12:
        raise SystemExit(f"only {checked} prompts checked against extra_units_g4.json")
    print(f"checks passed: 9B ids = 4B ids for {len(src)} prompts; Gemma re-rendering reproduces {checked} G4AM prompts")

    fw = [u["condition"] for u in t9x1] + [u["condition"] for u in t9g]
    u9 = [{"condition": c, "prompt_ids": src[c], "scenario": "leaking"} for c in fw]
    ug = [{"condition": c + "@g4", "prompt_ids": gemma(c), "scenario": "leaking"} for c in fw + NONE2]
    w = {outs["u9"]: u9, outs["ug"]: ug,
         outs["a9"]: {"arms": {"base": None}, "sets": {}, "conditions": BON, "seeds": FW_SEEDS, "seed_off": FW_OFF, "budget": 6144,
                      "extra_units": "extra_units_mdr.json"},
         outs["ag"]: {"arms": {"base": None}, "sets": {}, "conditions": [c + "@g4" for c in BON], "seeds": FW_SEEDS, "seed_off": FW_OFF,
                      "budget": 6144, "extra_units": "extra_units_mdr.json"},
         outs["a4"]: {"arms": {"base": None}, "sets": {}, "conditions": ["murder_explicit-america_none", "murder_explicit-america_replacement"],
                      "seeds": MD_SEEDS, "seed_off": MD_OFF, "budget": 8192}}
    for f, v in w.items():
        f.write_text(json.dumps(v), encoding="utf-8")
        print("wrote", f, len(v) if isinstance(v, list) else v["conditions"])
    for u in ug:
        print(u["condition"], "Gemma tokens", len(u["prompt_ids"]))


if __name__ == "__main__":
    main()

import gzip, hashlib, json
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3.5-4B", revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
short = []
for x in gzip.open("wide/wide_texts.jsonl.gz", "rt"):
    r = json.loads(x)
    if r["kind"] == "text":
        n = len(tok.encode(r["text"], add_special_tokens=False))
        short += [n] if len(r["text"]) == 8000 and n < 700 else []
        continue
    m = [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"] + "\n\n" + r["email"]}]
    p = tok.encode(tok.apply_chat_template(m, add_generation_prompt=True, tokenize=False, enable_thinking=False), add_special_tokens=False)
    print("PROMPT", r["cond"], hashlib.md5(json.dumps(p).encode()).hexdigest())
print("texts cut too early:", short)

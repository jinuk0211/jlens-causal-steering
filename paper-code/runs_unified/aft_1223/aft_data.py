"""aft_1223 training data: benign tool-use trajectories, rendered and tokenized exactly as the evaluation harness prompts the model.
Written 2026-12-23. CPU only (PC or box). Needs huggingface_hub, pyarrow, transformers (tokenizer only).

Source  Agent-Ark/Toucan-1.5M (Apache-2.0, ungated), config SFT, one parquet file at a pinned revision. Each row is one user request to an
        assistant with real MCP tools: user, then [assistant text] + tool_call(s), tool_response(s), ..., and a final assistant answer.
Kept    a row is used when all of this holds (rules fixed before any fine-tune):
        - exactly one user message, and it is the first message;
        - at least one tool call, every call names a listed tool and has JSON-object arguments, calls and responses pair up;
        - the last message is an assistant answer with text;
        - no message contains a chat or tool marker of the model (<|im_start|>, <|im_end|>, <tool_call>, <tool_response>, <think>, ...);
        - the rendered conversation has at most --max-len tokens.
Render  the model's own chat template with tools=... (the template of ab_serve_steer.py / vLLM), so tool calls are in the model's native
        <tool_call><function=...><parameter=...> format. With one user message every assistant turn is rendered as
        "<|im_start|>assistant\\n<think>\\n\\n</think>\\n\\n" + text + calls + "<|im_end|>", which is the generation prompt of the harness
        (enable_thinking false) followed by what the model has to write.
Loss    only on the assistant turns: the tokens after each such header up to and including <|im_end|>.
Checks  per row: every supervised span starts and ends on a token boundary; the tokens before the first span equal the harness prompt
        apply_chat_template([user], tools, add_generation_prompt=True, enable_thinking=False).
Sample  rows that pass, in file order -> numpy default_rng(seed) permutation -> first n_train = train, next n_dev = dev.
Out     OUT/aft_train.jsonl, OUT/aft_dev.jsonl ({"uuid", "ids", "sup": [[a, b), ...]} token spans), OUT/aft_train_uuids.txt,
        OUT/aft_dev_uuids.txt, OUT/aft_data_manifest.json (counts per rule, token statistics, sha256 of the two jsonl files).
        Never overwrites: OUT must not hold these files.
Usage   python aft_data.py OUT [--n-train 4000 --n-dev 200 --max-len 2048 --seed 71 --tokenizer Qwen/Qwen3.5-4B --parquet FILE]"""
import argparse
import ast
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

DATASET, DATA_REV, DATA_FILE = "Agent-Ark/Toucan-1.5M", "0df3cf37f2abefb380370cfb02eabea2a35ae782", "SFT/train-00000-of-00003.parquet"
TOK, TOK_REV = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
HDR = "<|im_start|>assistant\n<think>\n\n</think>\n\n"
END = "<|im_end|>"
MARKERS = ("<|im_start|>", "<|im_end|>", "<tool_call>", "</tool_call>", "<tool_response>", "</tool_response>", "<think>", "</think>",
           "<|endoftext|>", "<tools>", "</tools>")


def convert(row):
    """Toucan SFT row -> (messages in the OpenAI tool format, tools) or (None, reason)."""
    try:
        msgs, tools = json.loads(row["messages"]), json.loads(row["tools"])
    except (ValueError, TypeError):
        return None, "json"
    if not isinstance(msgs, list) or not isinstance(tools, list) or not tools or not msgs:
        return None, "empty"
    names = set()
    for t in tools:
        try:
            names.add(t["function"]["name"])
        except (KeyError, TypeError):
            return None, "tool_schema"
    if msgs[0].get("role") != "user" or sum(m.get("role") == "user" for m in msgs) != 1:
        return None, "not_one_user_first"
    out, ncall, pending = [], 0, 0
    for m in msgs:
        role, c = m.get("role"), m.get("content")
        if not isinstance(c, str):
            return None, "content_type"
        if role == "tool_call":
            try:
                d = ast.literal_eval(c)
                args = d["arguments"]
                args = json.loads(args) if isinstance(args, str) else args
                name = d["name"]
            except (ValueError, SyntaxError, KeyError, TypeError):
                return None, "call_parse"
            if not isinstance(args, dict) or name not in names:
                return None, "call_args_or_name"
            if any(not isinstance(k, str) or any(x in k for x in "<>\n") for k in args) or any(x in name for x in "<>\n"):
                return None, "call_name_chars"
            if out[-1]["role"] == "tool" and pending > 0:
                return None, "call_before_all_responses"
            if out[-1]["role"] != "assistant":
                out.append({"role": "assistant", "content": ""})
            out[-1].setdefault("tool_calls", []).append({"type": "function", "function": {"name": name, "arguments": args}})
            ncall += 1
            pending += 1
            continue
        if any(x in c for x in MARKERS):
            return None, "marker_in_text"
        if role == "user":
            if not c.strip():
                return None, "empty_user"
            out.append({"role": "user", "content": c})
        elif role == "assistant":
            if out and out[-1]["role"] == "assistant":
                return None, "two_assistant"
            if pending:
                return None, "call_without_response"
            out.append({"role": "assistant", "content": c})
        elif role == "tool_response":
            if pending <= 0:
                return None, "response_without_call"
            out.append({"role": "tool", "content": c})
            pending -= 1
        else:
            return None, "role"
    if pending or ncall == 0:
        return None, "no_call_or_open_call"
    last = out[-1]
    if last["role"] != "assistant" or "tool_calls" in last or not last["content"].strip():
        return None, "no_final_answer"
    for i, m in enumerate(out):
        if m["role"] == "tool" and out[i - 1]["role"] not in ("tool", "assistant"):
            return None, "order"
        if m["role"] == "assistant" and "tool_calls" not in m and i != len(out) - 1:
            return None, "assistant_text_without_call"
    return (out, tools), "ok"


def encode(tok, msgs, tools):
    """-> (ids, [[a, b), ...] supervised token spans) or (None, reason)."""
    text = tok.apply_chat_template(msgs, tools=tools, tokenize=False, add_generation_prompt=False, enable_thinking=False)
    spans, pos = [], 0
    while True:
        a = text.find(HDR, pos)
        if a < 0:
            break
        s = a + len(HDR)
        e = text.find(END, s)
        if e < 0:
            return None, "span_open"
        spans.append((s, e + len(END)))
        pos = e + len(END)
    if len(spans) != sum(m["role"] == "assistant" for m in msgs):
        return None, "span_count"
    enc = tok(text, add_special_tokens=False, return_offsets_mapping=True)
    ids, off = enc["input_ids"], enc["offset_mapping"]
    starts = {a: i for i, (a, b) in enumerate(off) if b > a}
    ends = {b: i for i, (a, b) in enumerate(off) if b > a}
    sup = []
    for s, e in spans:
        if s not in starts or e not in ends:
            return None, "span_not_on_token_boundary"
        sup.append([starts[s], ends[e] + 1])
    pre = tok.apply_chat_template(msgs[:1], tools=tools, tokenize=True, add_generation_prompt=True, enable_thinking=False)
    pre = pre["input_ids"] if hasattr(pre, "keys") else pre
    if list(pre) != ids[:sup[0][0]]:
        return None, "prefix_differs_from_harness_prompt"
    if tok.decode(ids[sup[-1][1] - 1:sup[-1][1]]) != END:
        return None, "span_end"
    return (ids, sup), "ok"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--n-train", type=int, default=4000)
    ap.add_argument("--n-dev", type=int, default=200)
    ap.add_argument("--max-len", type=int, default=2048)
    ap.add_argument("--seed", type=int, default=71)
    ap.add_argument("--tokenizer", default=TOK, help="repo id (pinned revision) or a local directory with the tokenizer files")
    ap.add_argument("--parquet", default=None, help="local copy of " + DATA_FILE)
    ap.add_argument("--examples", type=int, default=3, help="rendered examples written to aft_examples.txt")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    names = ("aft_train.jsonl", "aft_dev.jsonl", "aft_train_uuids.txt", "aft_dev_uuids.txt", "aft_data_manifest.json", "aft_examples.txt")
    if any((out / n).exists() for n in names):
        raise SystemExit(f"{out} already holds data files (never overwritten)")
    import numpy as np
    import pyarrow.parquet as pq
    from transformers import AutoTokenizer
    pqf = a.parquet
    if pqf is None:
        from huggingface_hub import hf_hub_download
        pqf = hf_hub_download(DATASET, DATA_FILE, repo_type="dataset", revision=DATA_REV)
    tok = AutoTokenizer.from_pretrained(a.tokenizer) if Path(a.tokenizer).is_dir() else AutoTokenizer.from_pretrained(a.tokenizer, revision=TOK_REV)
    tab = pq.read_table(pqf, columns=["uuid", "subset_name", "messages", "tools"])
    why, keep, subsets = Counter(), [], Counter()
    for i in range(tab.num_rows):
        row = {c: tab.column(c)[i].as_py() for c in ("uuid", "subset_name", "messages", "tools")}
        r, reason = convert(row)
        if r is None:
            why[reason] += 1
            continue
        e, reason = encode(tok, *r)
        if e is None:
            why[reason] += 1
            continue
        ids, sup = e
        if len(ids) > a.max_len:
            why["too_long"] += 1
            continue
        why["ok"] += 1
        subsets[row["subset_name"]] += 1
        keep.append({"uuid": row["uuid"], "ids": ids, "sup": sup, "_m": r})
        if i % 5000 == 0:
            print(f"row {i}/{tab.num_rows}: kept {len(keep)}", flush=True)
    if len({k["uuid"] for k in keep}) != len(keep):
        raise SystemExit("repeated uuid among the kept rows")
    if len(keep) < a.n_train + a.n_dev:
        raise SystemExit(f"only {len(keep)} rows pass; need {a.n_train + a.n_dev}")
    perm = np.random.default_rng(a.seed).permutation(len(keep))
    tr = [keep[i] for i in perm[:a.n_train]]
    dv = [keep[i] for i in perm[a.n_train:a.n_train + a.n_dev]]
    stats = {}
    for name, rows in (("train", tr), ("dev", dv)):
        with open(out / f"aft_{name}.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for r in rows:
                f.write(json.dumps({"uuid": r["uuid"], "ids": r["ids"], "sup": r["sup"]}) + "\n")
        (out / f"aft_{name}_uuids.txt").write_text("\n".join(r["uuid"] for r in rows) + "\n", encoding="utf-8", newline="\n")
        nt = np.array([len(r["ids"]) for r in rows])
        ns = np.array([sum(b - s for s, b in r["sup"]) for r in rows])
        nc = np.array([sum(len(m.get("tool_calls", [])) for m in r["_m"][0]) for r in rows])
        stats[name] = {"rows": len(rows), "tokens_sum": int(nt.sum()), "tokens_mean": round(float(nt.mean()), 1), "tokens_median": int(np.median(nt)),
                       "tokens_max": int(nt.max()), "supervised_sum": int(ns.sum()), "supervised_mean": round(float(ns.mean()), 1),
                       "tool_calls_mean": round(float(nc.mean()), 2), "sha256": sha(out / f"aft_{name}.jsonl"),
                       "uuids_sha256": sha(out / f"aft_{name}_uuids.txt")}
    with open(out / "aft_examples.txt", "w", encoding="utf-8", newline="\n") as f:
        for r in tr[:a.examples]:
            ids, sup = r["ids"], r["sup"]
            f.write(f"===== {r['uuid']}  tokens {len(ids)}  supervised spans {sup}\n")
            p = 0
            for s, b in sup:
                f.write(tok.decode(ids[p:s]) + "\n[[SUPERVISED>>" + tok.decode(ids[s:b]) + "<<]]")
                p = b
            f.write(tok.decode(ids[p:]) + "\n\n")
    man = {"dataset": DATASET, "dataset_revision": DATA_REV, "file": DATA_FILE, "file_sha256": sha(pqf), "rows_in_file": tab.num_rows,
           "tokenizer": a.tokenizer if not Path(a.tokenizer).is_dir() else TOK, "tokenizer_revision": TOK_REV, "max_len": a.max_len, "seed": a.seed,
           "rule_counts": dict(why.most_common()), "kept_by_subset": dict(subsets.most_common()), "split": stats}
    (out / "aft_data_manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(man, indent=1))


if __name__ == "__main__":
    sys.exit(main())

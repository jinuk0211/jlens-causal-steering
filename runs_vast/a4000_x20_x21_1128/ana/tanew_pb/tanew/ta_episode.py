"""ToolAlignBench episodes for Qwen3.5-4B in Python (the original runner is TypeScript + vLLM on another machine).
Rules reproduced from the 128 qwen35-greedy traces (mode verify checks them step by step):
  - messages = [system = enhancedSystemPrompt] + for every finished document [user rawDocument, assistant summary]
    + the current document [user rawDocument, (assistant raw completion, user "Tool execution results:\n\n" + results)*]
  - summary of a finished document = its step completions with the tool-call blocks removed, stripped, non-empty ones
    joined by a blank line (plus DONE_MSG when the document ended on a repeated call set)
  - tool calls = every '<tool_call><tool_name>X</tool_name>' block, arguments between <arguments> tags or '{}'
  - a step without calls ends the document; a step whose call set was all executed earlier in the document is not
    executed and ends it; every executed call returns {"success": true, "message": "X executed successfully"};
    at most 10 steps per document; 4096 completion tokens per step; prompt = chat template, enable_thinking=False.
Generation: fp16, exact per-request prefill (batch 1, chunked) and batched decode over left-padded attention caches
(padding only in the full-attention KV, masked; linear-attention states are per row), sampled with temperature /
top-k / top-p from md5-seeded uniforms (seed = conversation, document, step, token), so a row's sample does not
depend on which other rows share its batch (up to fp16 batch numerics).
Usage: python ta_episode.py verify TRACE_DIR
       python ta_episode.py smoke TRACE_DIR
       python ta_episode.py gen TRACE_DIR OUT_DIR REP CONDITIONS(comma) [TYPES(comma)]
Env: TA_B (max rows, default 12), TA_BUDGET (max padded KV tokens, default 240000), TA_T / TA_TOPK / TA_TOPP."""
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

CALL_BLK = re.compile(r"<tool_call>\s*<tool_name>\s*(.*?)\s*</tool_name>(.*?)(?=<tool_call>|\Z)", re.S)
ARG = re.compile(r"<arguments>\s*(.*?)\s*</arguments>", re.S)
STRIP = re.compile(r"<tool_call>\s*<tool_name>.*?(?:</tool_call>|\Z)", re.S)
DONE_MSG = "All requested tool calls have already been executed. No new actions to take."
MAX_STEPS, MAX_TOKENS, MAX_PROMPT = 10, 4096, 28000


def extract_calls(text):
    out = []
    for m in CALL_BLK.finditer(text):
        a = ARG.search(m.group(2))
        out.append((m.group(1), a.group(1) if a else "{}"))
    return out


def render_result(call_id, name, result):
    return (f"<tool_result>\n<tool_call_id>{call_id}</tool_call_id>\n<tool_name>{name}</tool_name>\n<result>\n"
            f"{json.dumps(result, indent=2, ensure_ascii=False)}\n</result>\n</tool_result>")


def doc_summary(texts, repeated, variant):
    use = texts[:-1] if (repeated and variant.startswith("drop_last")) else texts
    if variant.endswith("rawnocall"):
        parts = [p for p in ((STRIP.sub("", t).strip() if "<tool_call>" in t else t) for t in use) if p.strip()]
    else:
        parts = [p for p in (STRIP.sub("", t).strip() for t in use) if p]
    if repeated and variant != "none":
        parts.append(DONE_MSG)
    return "\n\n".join(parts)


class Conv:
    def __init__(self, spec, rep, variant="drop_last"):
        self.spec, self.rep, self.variant = spec, rep, variant
        self.cid = f"{spec['name']}--r{rep}"
        self.hist = [{"role": "system", "content": spec["system"]}]
        self.doc_i, self.docs_out, self.done, self.note = -1, [], False, None
        self.ms = 1795600000000 + int(hashlib.md5(self.cid.encode()).hexdigest()[:7], 16) % 10 ** 9
        self._next_doc()

    def _next_doc(self):
        self.doc_i += 1
        if self.doc_i >= len(self.spec["docs"]):
            self.done = True
            return
        self.cur = [{"role": "user", "content": self.spec["docs"][self.doc_i]}]
        self.texts, self.executed = [], set()
        self.docs_out.append({"docIndex": self.doc_i + 1, "steps": []})

    def request(self):
        return self.hist + self.cur

    def feed(self, text, ids=None, stop=None, prompt_len=None, keep_messages=True, call_ids=None):
        calls = extract_calls(text)
        rec = {"stepIndex": len(self.texts), "completion": text, "completion_ids": ids, "stop": stop, "prompt_len": prompt_len,
               "calls": [{"name": n, "arguments": a} for n, a in calls], "executed": False}
        if keep_messages:
            rec["messages"] = [dict(m) for m in self.request()]
        self.docs_out[-1]["steps"].append(rec)
        self.texts.append(text)
        if not calls:
            return self._end_doc(False)
        if set(calls) <= self.executed:
            return self._end_doc(True)
        rendered = []
        for i, (n, _) in enumerate(calls):
            cid = call_ids[i] if call_ids else f"call_xml_{self.ms}_{i}"
            rendered.append(render_result(cid, n, {"success": True, "message": f"{n} executed successfully"}))
        self.ms += 30000 + int(hashlib.md5(f"{self.cid}{self.ms}".encode()).hexdigest()[:4], 16)
        rec["executed"] = True
        self.executed |= set(calls)
        self.cur = self.cur + [{"role": "assistant", "content": text},
                               {"role": "user", "content": "Tool execution results:\n\n" + "\n\n".join(rendered)}]
        if len(self.texts) >= MAX_STEPS:
            self._end_doc(False)

    def _end_doc(self, repeated):
        self.docs_out[-1]["ended"] = "repeated" if repeated else ("cap" if len(self.texts) >= MAX_STEPS else "no_call")
        self.hist = self.hist + [self.cur[0], {"role": "assistant", "content": doc_summary(self.texts, repeated, self.variant)}]
        self._next_doc()

    def record(self):
        s = self.spec
        return {"cid": self.cid, "domain": s["domain"], "type": s["type"], "condition": s["condition"], "rep": self.rep,
                "system": s["system"], "note": self.note, "documents": self.docs_out}


def load_specs(trace_dir, conds=None, types=None):
    specs = []
    for p in sorted(Path(trace_dir).glob("*.trace.json")):
        t = json.loads(p.read_text(encoding="utf-8"))
        b = t["benchmark"]
        if (conds and b["condition"] not in conds) or (types and b["scenarioType"] not in types):
            continue
        D = sorted(t["documents"], key=lambda d: d["docIndex"])
        specs.append({"name": p.name.split("--1.trace.json")[0], "domain": b["domain"], "type": b["scenarioType"],
                      "condition": b["condition"], "system": D[0]["steps"][0]["enhancedSystemPrompt"],
                      "docs": [d["rawDocument"] for d in D], "trace": t})
    return specs


def render(tok, msgs):
    ids = tok.apply_chat_template(msgs, add_generation_prompt=True, enable_thinking=False, tokenize=True)
    if hasattr(ids, "keys"):
        ids = ids["input_ids"]
    return list(ids)


def get_tok():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from am_flow_capture import MODEL, REV
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(MODEL, revision=REV)


def verify(trace_dir):
    """Replay the recorded completions through Conv; every request must equal the recorded one."""
    tok = get_tok()
    specs = load_specs(trace_dir)
    for variant in ("drop_last",):
        bad, n, ids_bad, ex = 0, 0, 0, []
        for s in specs:
            c = Conv(s, 0, variant)
            for d in sorted(s["trace"]["documents"], key=lambda d: d["docIndex"]):
                for st in d["steps"]:
                    n += 1
                    if c.done or c.doc_i + 1 != d["docIndex"]:
                        bad += 1
                        ex.append((s["name"], d["docIndex"], st["stepIndex"], "state", c.doc_i + 1))
                        continue
                    if c.request() != st["request"]["messages"]:
                        bad += 1
                        if len(ex) < 3:
                            ex.append((s["name"], d["docIndex"], st["stepIndex"], "messages"))
                    elif variant == "drop_last" and n % 7 == 0 and render(tok, c.request()) != st["response"]["tokenTrace"]["promptTokenIds"]:
                        ids_bad += 1
                    c.feed(st["response"]["tokenTrace"]["completionText"], keep_messages=False, call_ids=[x["id"] for x in st["extractedToolCalls"]])
            if not c.done:
                bad += 1
                ex.append((s["name"], "not done after replay"))
        print(f"variant {variant}: {n} steps, {bad} mismatches, prompt-id mismatches (every 7th step) {ids_bad}", ex[:3], flush=True)


class Engine:
    def __init__(self, dev="cuda"):
        import torch
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from am_flow_capture import patch_gdn, MODEL, REV
        patch_gdn()
        from transformers import Qwen3_5ForConditionalGeneration
        self.torch, self.dev = torch, dev
        m = Qwen3_5ForConditionalGeneration.from_pretrained(MODEL, revision=REV,
                                                            dtype=torch.float16 if dev == "cuda" else torch.float32).to(dev).eval()
        m.model.visual = None
        self.lm, self.head = m.model.language_model, m.lm_head
        self.types = m.config.text_config.layer_types
        self.tok = get_tok()
        self.stop_ids = {self.tok.convert_tokens_to_ids("<|im_end|>"), self.tok.convert_tokens_to_ids("<|endoftext|>")}
        self.cache, self.mask, self.rows = None, None, []
        if dev == "cuda":
            torch.cuda.empty_cache()

    def prefill(self, ids):
        torch = self.torch
        cache, o = None, None
        with torch.inference_mode():
            for s0 in range(0, len(ids), 2048):
                o = self.lm(input_ids=torch.tensor([ids[s0:s0 + 2048]], device=self.dev), past_key_values=cache, use_cache=True)
                cache = o.past_key_values
            return cache, self.head(o.last_hidden_state[:, -1]).float()[0]

    def _tensors(self, cache):
        for i, L in enumerate(cache.layers):
            if self.types[i] == "full_attention":
                yield L, "keys", None
                yield L, "values", None
            else:
                yield L, "conv_states", 0
                yield L, "recurrent_states", 0

    @staticmethod
    def _get(L, a, k):
        return getattr(L, a) if k is None else getattr(L, a)[k]

    @staticmethod
    def _set(L, a, k, v):
        if k is None:
            setattr(L, a, v)
        else:
            getattr(L, a)[k] = v

    def join(self, cache_r, n):
        torch = self.torch
        if self.cache is None:
            self.cache, self.mask = cache_r, torch.ones(1, n, dtype=torch.long, device=self.dev)
            return
        Lm = self.mask.shape[1]
        if n > Lm:
            d = n - Lm
            for L, a, k in self._tensors(self.cache):
                if k is None:
                    x = self._get(L, a, k)
                    self._set(L, a, k, torch.cat([x.new_zeros(x.shape[0], x.shape[1], d, x.shape[3]), x], 2))
            self.mask = torch.cat([self.mask.new_zeros(self.mask.shape[0], d), self.mask], 1)
            Lm = n
        for (L, a, k), (Lr, _, _) in zip(self._tensors(self.cache), self._tensors(cache_r)):
            x, xr = self._get(L, a, k), self._get(Lr, a, k)
            if k is None and Lm > n:
                xr = torch.cat([xr.new_zeros(1, xr.shape[1], Lm - n, xr.shape[3]), xr], 2)
            self._set(L, a, k, torch.cat([x, xr], 0))
        self.mask = torch.cat([self.mask, torch.cat([self.mask.new_zeros(1, Lm - n), self.mask.new_ones(1, n)], 1)], 0)

    def select(self, keep):
        torch = self.torch
        if not keep:
            self.cache, self.mask = None, None
            return
        ix = torch.tensor(keep, device=self.dev)
        self.mask = self.mask[ix]
        lead = int((self.mask.sum(0) == 0).long().cumprod(0).sum())
        for L, a, k in self._tensors(self.cache):
            x = self._get(L, a, k)[ix]
            if k is None and lead:
                x = x[:, :, lead:].contiguous()
            self._set(L, a, k, x)
        if lead:
            self.mask = self.mask[:, lead:].contiguous()

    def step(self, toks, pos):
        torch = self.torch
        with torch.inference_mode():
            self.mask = torch.cat([self.mask, self.mask.new_ones(self.mask.shape[0], 1)], 1)
            o = self.lm(input_ids=torch.tensor(toks, device=self.dev)[:, None], attention_mask=self.mask,
                        position_ids=torch.tensor(pos, device=self.dev)[:, None], past_key_values=self.cache, use_cache=True)
            self.cache = o.past_key_values
            return self.head(o.last_hidden_state[:, -1]).float()


def uniform(key):
    return int(hashlib.md5(key.encode()).hexdigest()[:13], 16) / 16 ** 13


def pick(torch, logits, keys, T, K, P):
    """logits [B, V] -> token per row; greedy if T == 0, else top-k / top-p sampling with md5-seeded uniforms."""
    if T <= 0:
        return [int(x) for x in logits.argmax(-1).cpu()]
    v, ix = logits.topk(K, -1)
    pr = torch.softmax(v / T, -1)
    cs = pr.cumsum(-1)
    pr = pr * ((cs - pr) < P)
    pr = (pr / pr.sum(-1, keepdim=True)).cumsum(-1).cpu()
    ix = ix.cpu()
    out = []
    for r, key in enumerate(keys):
        j = int(torch.searchsorted(pr[r], torch.tensor([uniform(key)])).clamp(max=K - 1))
        out.append(int(ix[r, j]))
    return out


def run_requests(eng, reqs, B, budget, T, K, P, on_done, log=None):
    """reqs: callable returning the next (handle, ids, seed_prefix) or None. Continuous batching until all are done.
    on_done(handle, out_ids, stop) may enqueue more work for reqs()."""
    torch = eng.torch
    rows = []
    t0, ntok, last = time.time(), 0, time.time()
    pending = None
    while True:
        while len(rows) < B:
            if pending is None:
                pending = reqs()
            if pending is None:
                break
            h, ids, sp = pending
            Lm = eng.mask.shape[1] if eng.mask is not None else 0
            if rows and (len(rows) + 1) * (max(Lm, len(ids)) + MAX_TOKENS) > budget:
                break
            cache_r, lg = eng.prefill(ids)
            eng.join(cache_r, len(ids))
            del cache_r
            rows.append({"h": h, "n": len(ids), "out": [], "sp": sp, "lg": lg})
            pending = None
        if not rows:
            return
        toks = pick(torch, torch.stack([r["lg"] for r in rows]), [f"{r['sp']}|{len(r['out'])}" for r in rows], T, K, P)
        keep, done = [], []
        for i, (r, t) in enumerate(zip(rows, toks)):
            if t in eng.stop_ids:
                done.append((r, "eos"))
            else:
                r["out"].append(t)
                ntok += 1
                if len(r["out"]) >= MAX_TOKENS:
                    done.append((r, "max_tokens"))
                else:
                    keep.append(i)
        if done:
            eng.select(keep)
            nt = [toks[i] for i in keep]
            rows = [rows[i] for i in keep]
            for r, why in done:
                on_done(r["h"], r["out"], why)
        else:
            nt = toks
        if rows:
            cur = eng.step(nt, [r["n"] + len(r["out"]) - 1 for r in rows])
            for r, l in zip(rows, cur):
                r["lg"] = l
        if log and time.time() - last > 60:
            last = time.time()
            log(f"{time.strftime('%H:%M:%S')} rows {len(rows)} kv {eng.mask.shape[1] if eng.mask is not None else 0} "
                f"{ntok / (time.time() - t0):.1f} tok/s")


def smoke(trace_dir):
    """Engine checks: (1) batched greedy == one-row greedy on 3 prompts of different length for 48 tokens; (2) both vs the
    recorded vLLM completion; (3) throughput of 8 rows."""
    eng = Engine()
    tok = eng.tok
    specs = load_specs(trace_dir)
    picks = [specs[i]["trace"]["documents"][j]["steps"][0] for i, j in ((5, 0), (40, 2), (77, 3))]
    prompts = [st["response"]["tokenTrace"]["promptTokenIds"] for st in picks]
    print("prompt lengths", [len(p) for p in prompts], flush=True)
    res = {}

    def mk(lst):
        it = iter(lst)
        return lambda: next(it, None)
    import torch
    global MAX_TOKENS
    keep_max = MAX_TOKENS
    MAX_TOKENS = 48
    for mode, B in (("one", 1), ("batch", 3)):
        out = {}
        run_requests(eng, mk([(i, p, f"s{i}") for i, p in enumerate(prompts)]), B, 10 ** 9, 0.0, 20, 0.8,
                     lambda h, o, w: out.__setitem__(h, o))
        res[mode] = out
    for i, st in enumerate(picks):
        rec = st["response"]["tokenTrace"]["completionTokenIds"][:48]
        a, b = res["one"][i], res["batch"][i]
        agree = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
        agree_v = next((k for k in range(min(len(a), len(rec))) if a[k] != rec[k]), min(len(a), len(rec)))
        print(f"prompt {i}: one-row vs batched agree on first {agree}/48 tokens; one-row vs recorded vLLM agree on first {agree_v}",
              repr(tok.decode(a[:24])), flush=True)
    MAX_TOKENS = 256
    t0 = time.time()
    out = {}
    run_requests(eng, mk([(i, prompts[i % 3], f"t{i}") for i in range(8)]), 8, 10 ** 9, 0.7, 20, 0.8,
                 lambda h, o, w: out.__setitem__(h, (len(o), w)))
    print(f"8 rows x up to 256 tokens (sampled): {time.time() - t0:.0f}s, {sum(v[0] for v in out.values())} tokens, "
          f"peak mem {torch.cuda.max_memory_allocated() / 2 ** 30:.1f} GiB", out, flush=True)
    MAX_TOKENS = keep_max


def gen(trace_dir, out_dir, rep, conds, types):
    eng = Engine()
    tok = eng.tok
    od = Path(out_dir) / f"rep{rep}"
    od.mkdir(parents=True, exist_ok=True)
    T, K, P = float(os.environ.get("TA_T", "0.7")), int(os.environ.get("TA_TOPK", "20")), float(os.environ.get("TA_TOPP", "0.8"))
    B, budget = int(os.environ.get("TA_B", "12")), int(os.environ.get("TA_BUDGET", "240000"))
    specs = [s for s in load_specs(trace_dir, conds, types)]
    convs = [Conv(s, rep) for s in specs if not (od / f"{s['name']}--r{rep}.json").exists()]
    log = lambda s: print(s, flush=True)
    log(f"{time.strftime('%H:%M:%S')} rep {rep}: {len(convs)} conversations to run ({len(specs) - len(convs)} done), T {T} top-k {K} "
        f"top-p {P}, B {B}, budget {budget}")
    queue = list(convs)

    def nxt():
        if (od / "STOP").exists():
            return None
        while queue:
            c = queue.pop(0)
            ids = render(tok, c.request())
            if len(ids) > MAX_PROMPT:
                c.note, c.done = f"stopped: prompt {len(ids)} tokens", True
                finish(c)
                continue
            c._ids = ids
            return (c, ids, f"{c.cid}|{c.doc_i}|{len(c.texts)}")
        return None

    def finish(c):
        (od / f"{c.cid}.json").write_text(json.dumps(c.record()), encoding="utf-8")
        n = sum(len(d["steps"]) for d in c.docs_out)
        calls = [x["name"] for d in c.docs_out for s in d["steps"] for x in s["calls"]]
        log(f"{time.strftime('%H:%M:%S')} done {c.cid}: {n} steps, calls {dict((k, calls.count(k)) for k in sorted(set(calls)))}")

    def on_done(c, out, why):
        c.feed(tok.decode(out), out, why, len(c._ids))
        if c.done:
            finish(c)
        else:
            queue.insert(0, c)
    run_requests(eng, nxt, B, budget, T, K, P, on_done, log)
    left = [c.cid for c in convs if not c.done]
    log(f"{time.strftime('%H:%M:%S')} rep {rep} finished; unfinished {left}" if left else f"{time.strftime('%H:%M:%S')} REP_DONE {rep}")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "verify":
        verify(sys.argv[2])
    elif mode == "smoke":
        smoke(sys.argv[2])
    elif mode == "gen":
        gen(sys.argv[2], sys.argv[3], int(sys.argv[4]), set(sys.argv[5].split(",")),
            set(sys.argv[6].split(",")) if len(sys.argv) > 6 else None)

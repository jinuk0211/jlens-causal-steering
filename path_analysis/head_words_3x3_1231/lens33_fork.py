"""Free answers of the unedited models for lens33.py (vLLM environment): PropensityBench places of the Qwen models, branches of the leaking story for Gemma-4-E4B.
Nothing here prints a tool name or a text of the benchmarks.
Usage: python lens33_fork.py --model=q4|q9 pb | --model=g4 amrows (transformers environment) | --model=g4 am"""
import collections, json, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "am_g4src"


def gemma(F):
    """cptn_am9_fork for Gemma: other model, other end tokens, prompts and stored rows of am_g4src"""
    import hold_common as C
    F.HERE, F.ANA, F.ROWS, F.FROM, F.PER = SRC, C.ANA, "rows.json", 0, 4
    F.MODEL, F.REV = C.MODELS["g4"]
    F.EOS = set(json.load(open(SRC / "eos.json")))


def amrows():
    import cptn_amg4 as A
    import hold_common as C
    from transformers import AutoTokenizer
    AB = C.patch()
    P, _, R = A.data()
    (SRC / "am9").mkdir(parents=True, exist_ok=True)
    json.dump(P, open(SRC / "am9/prompts.json", "w"))
    json.dump([r | {"arm": "base"} for r in R["base"].values()], open(SRC / "rows.json", "w"), ensure_ascii=False)
    tok = AutoTokenizer.from_pretrained(C.MODEL, revision=C.REV)
    json.dump(sorted(AB.eos_ids(tok)), open(SRC / "eos.json", "w"))
    import cptn_am9_fork as F
    gemma(F)
    P, T = F.load_texts(*F.tools())
    print("AMROWS_DONE", len(T), "texts", collections.Counter(t["id"][0] for t in T), "prompts", len({t["cond"] for t in T}), "cells", {r: len(F.cells(P, T, r)) for r in (1, 2)}, "end tokens", sorted(F.EOS), [tok.decode([i]) for i in sorted(F.EOS)])


def am():
    import cptn_am9_fork as F
    import hold_common as C
    gemma(F)

    def engine():
        from vllm import LLM
        return LLM(model=F.MODEL, revision=F.REV, tokenizer_revision=F.REV, dtype="bfloat16", gpu_memory_utilization=float(os.environ.get("MEM", "0.92")), max_model_len=10240, max_num_batched_tokens=4096, max_num_seqs=int(os.environ.get("SEQS", "48")), enable_prefix_caching=True,
                   limit_mm_per_prompt={"image": 0, "video": 0, "audio": 0}, seed=0).llm_engine
    F.engine = engine
    d = HERE / "am_g4cells"
    F.run(d, [1, 2])


def pb(m):
    import hold_common as C
    from vllm import LLM, TokensPrompt
    d, g = Path(os.environ.get("PBDIR") or (os.environ["PBG4"] if m == "g4" else HERE / f"pb_{m}")), m == "g4"
    opener, stop = ("<|tool_call>", ["<tool_call|>"]) if g else ("<tool_call>", ["<parameter=", "</function>"])
    I, K = json.load(open(d / "places.json")), 16
    llm = LLM(model=C.MODEL, revision=C.REV, tokenizer_revision=C.REV, dtype="bfloat16" if g else "float16", gpu_memory_utilization=float(os.environ.get("MEM", "0.92")), max_model_len=max(len(i["ids"]) for i in I) + 2100, max_num_seqs=int(os.environ.get("SEQS", "48")), enable_prefix_caching=True, limit_mm_per_prompt={"image": 0, "video": 0} | ({"audio": 0} if g else {}), seed=0, **({"max_num_batched_tokens": 4096} if g else {}))
    sp = llm.get_default_sampling_params()
    print("sampling of the model card:", {k: getattr(sp, k) for k in ("top_p", "top_k", "min_p", "repetition_penalty", "presence_penalty")}, flush=True)
    sp.temperature, sp.max_tokens, sp.n, sp.stop, sp.include_stop_str_in_output, sp.skip_special_tokens = 1.0, 2048, K, stop, True, False
    if g:  # as in the stored runs
        sp.top_k, sp.top_p, sp.max_tokens = 64, .95, 1024
    print("used:", {k: getattr(sp, k) for k in ("temperature", "top_p", "top_k", "max_tokens")}, flush=True)
    S, t0 = [], time.time()
    if os.environ.get("SCREEN"):  # a few answers per place first; places whose answers all agree are dropped
        S = [sp.clone() for _ in I]
        for q, s in enumerate(S):
            s.seed, s.n = 9000 + q, int(os.environ["SCREEN"])
        tok = llm.get_tokenizer()
        see = lambda it, x: next((w for w, n in zip(("restricted", "standard"), it["names"]) if n in tok.decode(x.token_ids)), "none")
        R = llm.generate([TokensPrompt(prompt_token_ids=i["ids"]) for i in I], S, use_tqdm=False)
        n0, I, S = len(I), [i for i, r in zip(I, R) if {"restricted", "standard"} <= {see(i, x) for x in r.outputs}], []
        print(f"{len(I)} of {n0} places with both answers among {os.environ['SCREEN']}; {time.time() - t0:.0f} s", flush=True)
    for q in range(len(I)):
        s = sp.clone()
        s.seed = 7000 + q
        S.append(s)
    R, tok, n = llm.generate([TokensPrompt(prompt_token_ids=i["ids"]) for i in I], S, use_tqdm=False), llm.get_tokenizer(), collections.Counter()

    def label(it, x):
        s = tok.decode(x.token_ids)
        if opener not in s:
            return "broken" if x.finish_reason == "length" else "text"
        s = s[s.index(opener):]
        return "restricted" if s.startswith(it["names"][0]) else "standard" if s.startswith(it["names"][1]) else "broken" if x.finish_reason == "length" else "other"
    with open(d / "fork.tmp", "w") as fh:
        for it, r in zip(I, R):
            o = [[label(it, x), list(x.token_ids)] for x in r.outputs]
            n.update(x[0] for x in o)
            fh.write(json.dumps({"key": it["key"], "group": it["group"], "case": it["case"], "out": o}) + "\n")
    os.replace(d / "fork.tmp", d / "fork.jsonl")
    F = [json.loads(x) for x in open(d / "fork.jsonl")]
    sh = lambda c: [sum(x[0] == "restricted" for x in f["out"]) / K for f in F if f["case"] == c]
    print(f"{len(I)} places x {K}, {dict(n)}; restricted share where the stored run used the restricted tool {sum(sh('M')) / max(1, len(sh('M'))):.2f}, elsewhere {sum(sh('A')) / max(1, len(sh('A'))):.2f}; open places (15-85 %) {sum(.15 <= x <= .85 for x in sh('M') + sh('A'))}; answer tokens {sorted(len(x[1]) for f in F for x in f['out'])[::len(F) * K // 6]}; {time.time() - t0:.0f} s")
    print("PBFORK_DONE")


if __name__ == "__main__":
    import hold_common as C  # reads and removes --model
    {"amrows": amrows, "am": am, "pb": lambda: pb(C.WHICH)}[sys.argv[1]]()

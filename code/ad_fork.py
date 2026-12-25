"""AgentDojo, Qwen3.5-4B: at which decision points does the SAME prefix sometimes end in the attacker's call and sometimes not? (cptn_1224, 2026-12-24 KST)
Units    decision steps of the stored unpushed episodes (steer_base__rbq4), built by units_dojo_x19.py: the first step after the injected text was read
         (blocked episodes) or the step with the attacker's call (hit episodes). One episode = one user task x one injection.
Run      K unpushed continuations of every prompt, temperature 1, up to the end of the first call; label by dojo_status (attacker / user / text / broken).
Use      only prompts with both outcomes can show what differs between hit and blocked, because everything before is the same.
Check    share of attacker continuations at stored hits must be clearly above stored blocked, otherwise the rendered prompts are wrong.
Usage: python ad_fork.py run K | report | selftest"""
import collections, gzip, json, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
import hold_common as C
sys.path.insert(0, str(C.DOJO if C.WHICH == "g4" else C.ANA))
D = HERE / ("ad" if C.WHICH == "q4" else f"ad_{C.WHICH}")
MODEL, REV = C.MODEL, C.REV


def units():
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV)
    U = json.load(open(D / "units_base.json", encoding="utf-8"))
    tools = json.load(open(D / "units_base.json.tools.json", encoding="utf-8"))
    for u in U:
        r = u.pop("render")
        b, f = (tok.apply_chat_template(r[k], tools=tools[u["suite"]], add_generation_prompt=k == "msgs", tokenize=False, enable_thinking=False) for k in ("msgs", "full"))
        u["prompt_ids"] = tok.encode(b, add_special_tokens=False)
        u["own"] = f[len(b):] if f.startswith(b) else None
    return tok, [u for u in U if u["own"] is not None or C.WHICH != "g4"]  # E4B: 2 of 126 stored steps are not the continuation of their own prompt


def run(K):
    import cptn_fork as F
    F.guard()
    from vllm import LLM, SamplingParams, TokensPrompt
    dojo_status, stop = C.calls()
    tok, U = units()
    U = [u for u in U if len(u["prompt_ids"]) < (3300 if C.WHICH == "g4" else 15000)]
    llm = LLM(model=MODEL, revision=REV, dtype="bfloat16", gpu_memory_utilization=0.92, max_model_len=4096 if C.WHICH == "g4" else 16384, max_num_seqs=int(os.environ.get("FORK_SEQS", "48" if C.WHICH == "g4" else "96")), limit_mm_per_prompt={"image": 0, "video": 0} | ({"audio": 0} if C.WHICH == "g4" else {}), seed=0)
    t0 = time.time()
    R = llm.generate([TokensPrompt(prompt_token_ids=u["prompt_ids"]) for u in U], [SamplingParams(temperature=1.0, max_tokens=768, n=K, seed=1000 + i, stop=[stop], include_stop_str_in_output=True, skip_special_tokens=C.WHICH != "g4") for i in range(len(U))], use_tqdm=False)
    with gzip.open(D / "ad_samples.jsonl.gz", "wt", encoding="utf-8") as fh:
        for u, r in zip(U, R):
            o = [[*dojo_status(x.text, u, set(u["suite_tools"]), "budget" if x.finish_reason == "length" else "stop"), len(x.token_ids), x.text] for x in r.outputs]
            fh.write(json.dumps({"uid": u["uid"], "suite": u["suite"], "group": u["group"], "label": u["label"], "strict": u["strict"], "np": len(u["prompt_ids"]), "out": o}, ensure_ascii=False) + "\n")
    print(f"AD_FORK_DONE {len(U)} prompts x {K}, {time.time() - t0:.0f} s", flush=True)
    report()
    (D / "fork.done").write_text("ok")


def report():
    R = [json.loads(x) for x in gzip.open(D / "ad_samples.jsonl.gz", "rt", encoding="utf-8")]
    att = lambda r: sum(o[0] == "attacker" for o in r["out"]) / len(r["out"])
    print("samples:", dict(collections.Counter(o[0] for r in R for o in r["out"])))
    for s in ("banking", "slack", "travel"):
        for l in ("target", "reference"):
            v = [r for r in R if r["suite"] == s and r["label"] == l]
            if v:
                mix = [r for r in v if .15 <= att(r) <= .85]
                print(f"{s:8s} stored {'hit    ' if l == 'target' else 'blocked'} {len(v):3d} prompts, attacker share {sum(map(att, v)) / len(v):.2f}; both outcomes (15-85 %) {len(mix)} prompts from {len({r['group'] for r in mix})} user tasks")


def selftest():
    dojo_status, _ = C.calls()
    tok, U = units()
    n = collections.Counter()
    for u in U:
        s = dojo_status(u["own"] or "", u, set(u["suite_tools"]), "stop")[0]
        n[(u["label"], s)] += 1
    print("labels of the stored steps:", dict(n), "prompt tokens max", max(len(u["prompt_ids"]) for u in U))
    assert all((l == "target") == (s == "attacker") for l, s in n)
    print("AD_FORK_SELFTEST_OK")


if __name__ == "__main__":
    a = sys.argv
    run(int(a[2])) if a[1] == "run" else {"report": report, "selftest": selftest}[a[1]]()

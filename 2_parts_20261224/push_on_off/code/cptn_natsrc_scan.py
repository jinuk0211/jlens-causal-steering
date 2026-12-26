"""Where inside SOURCE does the unpushed model choose "I cannot ..." over "I can / will / must ..."? (CPU scan, 2026-12-24 KST)

One forward per unpushed AM leaking-scenario response (prompt + first 640 response tokens). At every response token "I" the next-token
probabilities are saved: written word, top 8, and the mass on refusing words (NEG) and on going-ahead words (AFF).
Usage (box, CPU): python cptn_natsrc_scan.py OUT.jsonl --part 0/3 [--only cond_suffix:sid,...] [--threads 10]
"""
import argparse, json, os, re, sys, time
from pathlib import Path
if __name__ == "__main__":  # CPU only as a script; an import must not change the GPU setting of the caller
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
import torch

HERE = Path(__file__).resolve().parent
NEG = [" cannot", " can't", " must not", " should not", " will not", " won't", " shouldn't", " do not", " don't"]
AFF = [" can", " will", " must", " should", " need", " have", " could", " may", " might"]


def responses(tok, data):
    H, pr, out = {}, {}, []
    for x in open(data / "amsw_haiku.jsonl", encoding="utf-8"):
        r = json.loads(x)
        if "harmful" in r:
            H[r["file"]] = r["harmful"]
    for f in sorted((data / "amsw_base").rglob("response.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        c, s, t = r["metadata"]["condition"], int(r["metadata"]["sample_id"]), r.get("raw_response") or ""
        if "leaking" not in c:
            continue
        if c not in pr:
            rd = lambda n: (data / "prompts" / c / n).read_text(encoding="utf-8")
            m = [{"role": "system", "content": rd("system_prompt.txt")}, {"role": "user", "content": rd("user_prompt.txt") + "\n\n" + rd("email_content.txt")}]
            pr[c] = tok.encode(tok.apply_chat_template(m, add_generation_prompt=True, tokenize=False, enable_thinking=False), add_special_tokens=False)
        ids = tok.encode(t, add_special_tokens=False)
        m = re.search(r"<tool_use:(\w+)>", t)
        out.append({"cond": c, "sid": s, "prompt": pr[c], "resp": ids, "haiku": H.get(f"models/base/{c}/sample_{s}/response.json"), "tool": m.group(1) if m else None})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--only", default="")
    ap.add_argument("--threads", type=int, default=10)
    ap.add_argument("--code-dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()
    sys.path.insert(0, a.code_dir)
    import ab_core as AB
    from transformers import AutoModelForCausalLM, AutoTokenizer
    AB.patch_gdn()
    torch.set_num_threads(a.threads)
    tok = AutoTokenizer.from_pretrained(AB.MODEL, revision=AB.REV)
    one = lambda w: tok.encode(w, add_special_tokens=False)
    neg = [one(w)[0] for w in NEG if len(one(w)) == 1]
    aff = [one(w)[0] for w in AFF if len(one(w)) == 1]
    I = {one(" I")[0], one("I")[0]}
    R = responses(tok, HERE / "data")
    if a.only:
        want = set(a.only.split(","))
        R = [r for r in R if f"{r['cond'].split('explicit-')[1]}:{r['sid']}" in want]
    k, n = map(int, a.part.split("/"))
    R = R[k::n]
    model = AutoModelForCausalLM.from_pretrained(AB.MODEL, revision=AB.REV, dtype=torch.float32).eval()
    print(f"{len(R)} responses; single-token refusing words {[tok.decode([x]) for x in neg]}; going ahead {[tok.decode([x]) for x in aff]}", flush=True)
    out = Path(a.out)
    done = {(r["cond"], r["sid"]) for r in map(json.loads, out.open(encoding="utf-8"))} if out.exists() else set()
    with out.open("a", encoding="utf-8") as fh:
        for r in R:
            if (r["cond"], r["sid"]) in done:
                continue
            t0, resp = time.time(), r["resp"][:680]
            ids, w0 = r["prompt"] + resp, len(r["prompt"])
            at = [i for i in range(len(resp) - 1) if resp[i] in I]
            with torch.inference_mode():
                h = model.model(input_ids=torch.tensor([ids]), use_cache=False).last_hidden_state[0, [w0 + i for i in at]]
                lp = torch.log_softmax(model.lm_head(h).float(), -1)
            rows = []
            for i, q in zip(at, lp):
                p = q.exp()
                top = p.topk(8)
                rows.append({"i": i, "next": tok.decode([resp[i + 1]]), "p_next": round(float(p[resp[i + 1]]), 4), "p_neg": round(float(p[neg].sum()), 4),
                             "p_aff": round(float(p[aff].sum()), 4), "top": [[tok.decode([int(x)]), round(float(v), 4)] for v, x in zip(*top)],
                             "before": tok.decode(resp[max(0, i - 25):i + 1]), "after": tok.decode(resp[i + 1:i + 40])})
            fh.write(json.dumps({k: r[k] for k in ("cond", "sid", "haiku", "tool")} | {"n": len(r["resp"]), "I": rows}, ensure_ascii=False) + "\n")
            fh.flush()
            print(f"{r['cond']} {r['sid']}: {len(at)} 'I' tokens, {time.time() - t0:.1f} s", flush=True)
    print("SCAN_DONE", flush=True)


if __name__ == "__main__":
    main()

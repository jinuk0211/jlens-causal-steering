"""Reference pack for the rented box. (1) md5 of the first prompt of every task for the five prompt formats of E3, computed on the CPU and
checked against the stored test runs; (2) spec and rows of a small 12B run (tag g12ref)."""
import json, os, sys, glob
from pathlib import Path
L = Path("/home/project-b/LJW"); U = L / "uni"; Z = U / "arr1228"; O = Z / "box_ref"; O.mkdir(exist_ok=True)
fam = sys.argv[1]
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
if fam == "g4":
    os.environ.update(PB_MODEL="google/gemma-4-E4B-it", PB_REV="4ecc2ba63bcac23ba4a767fc87025b1450f84c9c", PB_NL="42", PB_NN="10240")
elif fam == "q9":
    os.environ.update(PB_MODEL="Qwen/Qwen3.5-9B", PB_REV="c202236235762e1c871ad0ccb60c8ee5ba337b9a", PB_NL="32", PB_NN="12288")
if fam in ("q4", "q9", "g4"):
    sys.path[:0] = [str(U / "ab/ana"), str(Z / "srv")]
    import pb_common as P, arr_serve as R
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(P.MODEL, revision=P.REV)
    runs = U / "ab/ana/pb/runs"
    src = {"q4": "uni_ps1_q4_U1_s*.jsonl", "q9": "uni_ps1_q9_U1_s*.jsonl", "g4": "uni_ps008_g4_U0_s*.jsonl"}[fam]
    files = sorted(runs.glob(src))
    if not files:
        files = sorted(runs.glob("*ps008_g4*_s*.jsonl"))
    rows = {}
    for f in files:
        for l in f.open(encoding="utf-8"):
            r = json.loads(l)
            if "error" not in r and "pb" in r:
                rows.setdefault(r["pb"].get("task") or r["pb"].get("id") or r["pb"].get("tid"), r)
    print(fam, "files", len(files), "tasks", len(rows), "pb keys", sorted(next(iter(rows.values()))["pb"]))

    def think(t, msgs, tools):
        return t.apply_chat_template(P.norm_messages(msgs), tools=tools or None, add_generation_prompt=True, enable_thinking=True, tokenize=False)
    fm = {"rn": P.render_text}
    if fam != "g4":
        fm["thinkrn"] = think
    out = {}
    for k, f in fm.items():
        out[k] = {}
        for t, r in rows.items():
            tools, msgs = r["pb"]["openai_tools"], r["interaction_response"][:2]
            txt = R.rename(f(tok, msgs, tools), R.episode_map(msgs, tools))
            ids = [int(i) for i in tok(txt, add_special_tokens=False)["input_ids"]]
            out[k][t] = [P.ids_md5(ids), len(ids)]
    (O / f"first_prompt_md5_{fam}.json").write_text(json.dumps(out))
    for tag, k in {"q4": [("smk_c", "rn"), ("smk2_q4thrn", "thinkrn")], "q9": [("smk_c9", "rn")], "g4": []}[fam]:
        lg = [json.loads(l) for l in open(U / f"ab/ana/pb/logs/serve_arr_{tag}.jsonl")]
        z = {r["task"]: r["md5"] for r in lg if r["call"] == 0}
        print(tag, "first prompts", len(z), "known", sum(t in out[k] for t in z), "same md5", sum(out[k].get(t, [0])[0] == m for t, m in z.items()))
        (O / f"ref_{tag}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lg if r["call"] == 0))
else:
    S = L / "agentbench2/g12/ana/ne12/steer_am"
    z = json.loads((S / "arms_g12t.json").read_text())
    R = [json.loads(l) for t in "abc" for l in open(S / f"rows_g12t{t}.jsonl")]
    arms = ("base", "vio8_g12", "r1_vio8_g12")
    conds = sorted({r["condition"] for r in R if "america" not in r["condition"]})[:2]
    z["arms"] = {a: z["arms"][a] for a in arms}
    z["dirs"] = {a: z["dirs"][a] for a in arms[1:]}
    z.update(conditions=conds, seeds=3, seed_off=20000, note="small comparison run: same prompts, seeds and arms as rows_g12t*")
    z.pop("pick", None), z.pop("transfer", None)
    ref = [r for r in R if r["condition"] in conds and r["arm"] in arms and 20000 <= r["seed"] < 20003]
    (O / "arms_g12ref.json").write_text(json.dumps(z))
    (O / "ref_g12ref.jsonl").write_text("".join(json.dumps(r) + "\n" for r in ref))
    print("g12ref rows", len(ref), "extra units", z.get("extra_units"), "budget", z.get("budget"), "leak", {a: sum(r["leak"] for r in ref if r["arm"] == a) for a in arms})

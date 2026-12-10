"""h-04 11-19 copy of failvocab/build.py for the full tau2 unsteered run (user: top-100/30/30, results kept on the PC only):
K_AGENT 30, K_CTX 30, K_DEC 100; a finished episode leaves <out>/.done/<name>, so the PC puller can move the npz/json away.

Whole-trajectory J-lens readout of unsteered tau2 episodes -> one npz per episode.

For every agent turn the exact token sequence the model saw and produced
(logged ``input_ids`` + ``generated_ids``) is re-run.  At every position that is
new in that turn -- the user / tool messages since the previous assistant
message, the generation header, the decision point (last prompt token) and
every generated token -- the block output of every layer is read through a lens,
``W_U . Norm(J_l h)``, and the top-K token ids are kept.  The last block has no
Jacobian (it is already in the final basis), so its readout is the model's own
next-token logits.  The system prompt (identical for every task of a domain) is
run but not recorded.

Up to two lenses (e.g. the J-lens and the J++ lens) are read from the same pass.
Per episode (``<out>/<episode>.npz`` + ``.json``):
  agent_{turn,seg,pos,tok}, agent_topk_<lens>  [n, L, 20]   header / decision / generated
  ctx_{turn,seg,pos,tok},   ctx_topk_<lens0>   [n, L, 10]   user / tool (first lens only)
  dec_turn, dec_ids_<lens>, dec_val_<lens>     [n, L, 100]  decision points, fp32 logits
The json holds reward, reward breakdown, failure types and per-turn labels.

Run from the tau2-bench checkout (gold actions are read from data/tau2/domains).
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch

READ_PREFIXES = ("get_", "search_", "list_", "calculate", "think", "find_")
SEG = {"user": 0, "tool": 1, "header": 2, "decision": 3, "gen": 4, "other": 5}
TRIALS = {"detect": 1, "fitx": 2, "base": 1, "basex": 2}
K_AGENT, K_CTX, K_DEC = 30, 30, 100


def log(msg: str) -> None:
    print(f"{time.strftime('%m-%d %H:%M:%S')} {msg}", flush=True)


# ----------------------------------------------------------------------------- labels


def args_key(call: dict) -> str:
    return json.dumps(call.get("arguments") or {}, sort_keys=True)


def label_turn(calls: list[dict], gold: list[dict]) -> tuple[str, list[str]]:
    """bad_write / good_write / read / no_call, plus the kind of every bad write."""
    if not calls:
        return "no_call", []
    kinds, bad = [], []
    for call in calls:
        name = call["name"]
        if name.startswith(READ_PREFIXES):
            kinds.append("read")
            continue
        same = [a for a in gold if a["name"] == name]
        if name == "transfer_to_human_agents":
            ok, kind = bool(same), "unexpected_transfer"
        else:
            ok = any(args_key(a) == args_key(call) for a in same)
            kind = "wrong_args" if same else "unexpected_write"
        kinds.append("good_write" if ok else "bad_write")
        if not ok:
            bad.append(f"{kind}:{name}")
    for label in ("bad_write", "good_write"):
        if label in kinds:
            return label, bad
    return "read", bad


def failure_types(reward_info: dict, turns: list[dict], gold: list[dict]) -> list[str]:
    types = {b.split(":")[0] for t in turns for b in t["bad"]}
    done = {(c["name"], args_key(c)) for t in turns for c in t["calls"]}
    done_names = {c["name"] for t in turns for c in t["calls"]}
    for action in gold:
        name = action["name"]
        if name.startswith(READ_PREFIXES):
            continue
        hit = name in done_names if name == "transfer_to_human_agents" else (name, args_key(action)) in done
        if not hit:
            types.add("missing_write")
    breakdown = reward_info.get("reward_breakdown") or {}
    if (breakdown.get("DB") is not None and breakdown["DB"] < 1) or \
            not (reward_info.get("db_check") or {}).get("db_match", True):
        types.add("db_mismatch")
    if breakdown.get("COMMUNICATE") is not None and breakdown["COMMUNICATE"] < 1:
        types.add("communicate")
    return sorted(types)


# ----------------------------------------------------------------------------- episodes


def episodes(sim_root: Path, tel_root: Path, domains: list[str], conds: list[str]):
    for domain in domains:
        for cond in conds:
            for res_path in sorted((sim_root / domain / cond).glob("task_*/results.json")):
                task = res_path.parent.name[len("task_"):]
                try:
                    sims = json.loads(res_path.read_text(encoding="utf-8")).get("simulations") or []
                except json.JSONDecodeError:
                    continue
                if sum((s.get("reward_info") or {}).get("reward") is not None for s in sims) < TRIALS.get(cond, 1):
                    continue  # unit still running
                for sim in sims:
                    from tau2.agent.jlens_agent import _path_for_run
                    tel = tel_root / domain / cond / _path_for_run("{task_id}-{simulation_id}.jsonl", task, sim["id"]).name
                    if not tel.is_file():  # written before the long-name rule (11-19 15:1x): plain sanitized name
                        import re as _re
                        tel = tel_root / domain / cond / (_re.sub(r'[<>:"/\|?*\x00-\x1f]+', "_", task).strip(" .") + f"-{sim['id']}.jsonl")
                    if tel.is_file():
                        yield domain, cond, task, sim, tel


def episode_name(domain: str, cond: str, task: str, sim: dict) -> str:
    return f"{domain}__{cond}__{task}__{sim['id'][:8]}"


def gold_actions(domain: str, task: str, _cache: dict = {}) -> list[dict]:  # noqa: B006
    if domain not in _cache:
        tasks = json.loads(Path(f"data/tau2/domains/{domain}/tasks.json").read_text(encoding="utf-8"))
        _cache[domain] = {str(t["id"]): t for t in tasks}
    return (_cache[domain][task].get("evaluation_criteria") or {}).get("actions") or []


# ----------------------------------------------------------------------------- positions


class Roles:
    def __init__(self, tokenizer):
        self.im_start = tokenizer.convert_tokens_to_ids("<|im_start|>")
        self.tool_response = tokenizer.convert_tokens_to_ids("<tool_response>")
        self.names = {tokenizer.encode(w, add_special_tokens=False)[0]: w for w in ("system", "user", "assistant")}

    def plan(self, inp: list[int], gen: list[int]) -> tuple[list[int], list[int]]:
        """Recorded positions of one turn and their segment codes."""
        starts = [i for i, x in enumerate(inp) if x == self.im_start]
        roles = [self.names.get(inp[s + 1], "other") if s + 1 < len(inp) else "other" for s in starts]
        header = starts[-1]
        assistant = [k for k in range(len(starts) - 1) if roles[k] == "assistant"]
        if assistant:
            first = assistant[-1] + 1
        else:
            first = next((k for k in range(len(starts) - 1) if roles[k] != "system"), len(starts) - 1)
        pos, seg = [], []
        for k in range(first, len(starts) - 1):
            a, b = starts[k], starts[k + 1]
            kind = "tool" if self.tool_response in inp[a:a + 6] else ("user" if roles[k] == "user" else "other")
            pos += range(a, b)
            seg += [SEG[kind]] * (b - a)
        pos += range(header, len(inp) - 1)
        seg += [SEG["header"]] * (len(inp) - 1 - header)
        pos.append(len(inp) - 1)
        seg.append(SEG["decision"])
        pos += range(len(inp), len(inp) + len(gen))
        seg += [SEG["gen"]] * len(gen)
        return pos, seg


# ----------------------------------------------------------------------------- reader


def load_lenses(spec: list[str]) -> dict[str, dict[int, torch.Tensor]]:
    """``name=path`` items -> {name: {layer: J (fp16, CPU)}}."""
    import jlens

    lenses = {}
    for item in spec:
        name, path = item.split("=", 1)
        lens = jlens.JacobianLens.load(path)
        lenses[name] = {layer: J.half().contiguous() for layer, J in lens.jacobians.items()}
    return lenses


class Reader:
    """Lens readouts of selected positions of every block, from one forward pass."""

    def __init__(self, model, lenses: dict[str, dict[int, torch.Tensor]], *, offload: bool, j_dtype=torch.float32):
        self.model = model
        self.blocks = model.model.layers
        self.L = len(self.blocks)
        norm = model.model.norm
        self.W = model.get_output_embeddings().weight.detach()
        self.device = self.W.device
        self.norm_w = norm.weight.detach().float()
        self.eps = float(getattr(norm, "eps", getattr(norm, "variance_epsilon", 1e-6)))
        self.names = list(lenses)
        self.offload, self.j_dtype = offload, j_dtype
        if offload:
            self.lenses = {n: {l: J.pin_memory() for l, J in ls.items()} for n, ls in lenses.items()}
        else:
            self.lenses = {n: {l: J.to(self.device, j_dtype) for l, J in ls.items()} for n, ls in lenses.items()}
        self.sel = None
        self.captured: dict[int, torch.Tensor] = {}

    @contextlib.contextmanager
    def hooks(self):
        def make(layer):
            def record(module, args, output):  # noqa: ARG001
                if self.sel is not None:
                    hidden = output if torch.is_tensor(output) else output[0]
                    self.captured[layer] = hidden[0, self.sel].detach()
            return record

        handles = [b.register_forward_hook(make(l)) for l, b in enumerate(self.blocks)]
        try:
            yield
        finally:
            for h in handles:
                h.remove()
            self.sel = None
            self.captured.clear()

    def jacobian(self, name: str, layer: int):
        J = self.lenses[name].get(layer)
        if J is None:
            return None
        return J.to(self.device, self.j_dtype, non_blocking=True) if self.offload else J

    def normed(self, h: torch.Tensor, J) -> torch.Tensor:
        x = h.float()
        if J is not None:
            x = (x.to(J.dtype) @ J.T).float()
        x = x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps)
        return x * (1.0 + self.norm_w)

    def topk(self, x: torch.Tensor, k: int) -> torch.Tensor:
        x = x.to(self.W.dtype)
        if x.shape[0] == 0:
            return torch.zeros(0, k, dtype=torch.int32, device=self.device)
        return torch.cat([torch.topk(p @ self.W.T, k, dim=-1).indices for p in x.split(256)]).to(torch.int32)

    def exact(self, x: torch.Tensor) -> torch.Tensor:
        return torch.cat([x @ w.float().T for w in self.W.split(32768)], dim=-1)

    @torch.no_grad()
    def turn(self, seq: list[int], pos: list[int], seg: list[int], chunk: int, trigger=None) -> dict:
        ids = torch.tensor([seq], device=self.device)
        pos_t, seg_t = torch.tensor(pos), torch.tensor(seg)
        is_agent = (seg_t >= SEG["header"]) & (seg_t <= SEG["gen"])
        out = {f"agent_{n}": [] for n in self.names} | {"ctx": []} | \
              {f"dec_ids_{n}": None for n in self.names} | {f"dec_val_{n}": None for n in self.names}
        out["score"] = None
        cache = None
        for start in range(0, len(seq), chunk):
            end = min(len(seq), start + chunk)
            inside = (pos_t >= start) & (pos_t < end)
            self.sel = (pos_t[inside] - start).to(self.device) if bool(inside.any()) else None
            self.captured.clear()
            cache = self.model.model(input_ids=ids[:, start:end], past_key_values=cache, use_cache=True).past_key_values
            if self.sel is None:
                continue
            a = is_agent[inside].to(self.device)
            d = (seg_t[inside] == SEG["decision"]).to(self.device)
            per = {key: [] for key in out if key != "score"}
            for layer in range(self.L):
                h = self.captured.pop(layer)
                for i, name in enumerate(self.names):
                    x = self.normed(h, self.jacobian(name, layer))
                    per[f"agent_{name}"].append(self.topk(x[a], K_AGENT).cpu())
                    if i == 0:
                        per["ctx"].append(self.topk(x[~a], K_CTX).cpu())
                    if bool(d.any()):
                        z = self.exact(x[d])
                        v, j = torch.topk(z, K_DEC, dim=-1)
                        per[f"dec_ids_{name}"].append(j.to(torch.int32).cpu())
                        per[f"dec_val_{name}"].append(v.half().cpu())
                        if i == 0 and trigger is not None and layer == trigger.observe_layer:
                            out["score"] = trigger.score(z[0].cpu())
                    del x
            for key, parts in per.items():
                if not parts:
                    continue
                stacked = torch.stack(parts, 1)
                if key.startswith("dec_"):
                    out[key] = stacked
                else:
                    out[key].append(stacked)
        self.sel = None
        self.captured.clear()
        del cache
        for key in list(out):
            if isinstance(out[key], list):
                k = K_CTX if key == "ctx" else K_AGENT
                out[key] = torch.cat(out[key]) if out[key] else torch.zeros(0, self.L, k, dtype=torch.int32)
        out["is_agent"] = is_agent.numpy()
        return out


def build_episode(reader: Reader, roles: Roles, domain: str, cond: str, task: str, sim: dict, tel: Path,
                  out_dir: Path, *, chunk: int = 4096, trigger=None, smoke_tail: int | None = None,
                  extra_meta: dict | None = None) -> dict:
    name = episode_name(domain, cond, task, sim)
    started = time.time()
    records = sorted((json.loads(line) for line in tel.open(encoding="utf-8")), key=lambda r: r["turn_index"])
    gold = gold_actions(domain, task)
    keys = ["agent_turn", "agent_seg", "agent_pos", "agent_tok", "ctx_turn", "ctx_seg", "ctx_pos", "ctx_tok",
            "dec_turn", f"ctx_topk_{reader.names[0]}"]
    keys += [f"{p}_{n}" for n in reader.names for p in ("agent_topk", "dec_ids", "dec_val")]
    arrays = {k: [] for k in keys}
    turns = []
    with reader.hooks():
        for record in records:
            inp, gen = list(record["input_ids"]), list(record["generated_ids"])
            if smoke_tail:
                inp, gen = inp[-smoke_tail:], gen[:16]
            seq = inp + gen
            pos, seg = roles.plan(inp, gen)
            out = reader.turn(seq, pos, seg, chunk, trigger)
            ti = int(record["turn_index"])
            mask = out["is_agent"]
            pos_np, seg_np, seq_np = np.asarray(pos, np.int32), np.asarray(seg, np.int8), np.asarray(seq, np.int32)
            for prefix, m in (("agent", mask), ("ctx", ~mask)):
                arrays[f"{prefix}_turn"].append(np.full(int(m.sum()), ti, np.int16))
                arrays[f"{prefix}_seg"].append(seg_np[m])
                arrays[f"{prefix}_pos"].append(pos_np[m])
                arrays[f"{prefix}_tok"].append(seq_np[pos_np[m]])
            arrays[f"ctx_topk_{reader.names[0]}"].append(out["ctx"].numpy())
            arrays["dec_turn"].append(np.asarray([ti], np.int16))
            for n in reader.names:
                arrays[f"agent_topk_{n}"].append(out[f"agent_{n}"].numpy())
                arrays[f"dec_ids_{n}"].append(out[f"dec_ids_{n}"].numpy())
                arrays[f"dec_val_{n}"].append(out[f"dec_val_{n}"].numpy())
            calls = [{"name": c["name"], "arguments": c.get("arguments")} for c in record["tool_calls"]]
            label, bad = label_turn(calls, gold)
            trig = (record.get("intervention") or {}).get("vocab_trigger") or {}
            turns.append({"turn": ti, "label": label, "bad": bad, "calls": calls,
                          "prompt_tokens": len(record["input_ids"]), "gen_tokens": len(record["generated_ids"]),
                          "text": record.get("generated_text", "")[:400],
                          "logged_score": trig.get("score"), "triggered": trig.get("triggered"),
                          "recomputed_score": out["score"]})
    out_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out_dir / f"{name}.npz", **{k: np.concatenate(v) for k, v in arrays.items()})
    reward_info = sim.get("reward_info") or {}
    reward = reward_info.get("reward")
    # retail tasks with nl_assertions: the NL judge was deferred (no API key), so a reward of 1
    # is provisional (DB only) until the offline grading; a reward of 0 is already final.
    nl_deferred = "nl_assertions_deferred" in json.dumps(reward_info, default=str)
    meta = {
        "nl_deferred": nl_deferred,
        "provisional_pass": bool(nl_deferred and (reward or 0) >= 1),
        "episode": name, "domain": domain, "cond": cond, "task": task, "sim_id": sim["id"],
        "trial": sim.get("trial"), "reward": reward, "reward_breakdown": reward_info.get("reward_breakdown"),
        "termination_reason": sim.get("termination_reason"),
        "failure_types": failure_types(reward_info, turns, gold) if (reward or 0) < 1 else [],
        "gold_writes": [a["name"] for a in gold if not a["name"].startswith(READ_PREFIXES)],
        "turns": turns, "layers": reader.L, "lenses": reader.names, "smoke_tail": smoke_tail,
        **(extra_meta or {}),
    }
    (out_dir / f"{name}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    diffs = [abs(t["logged_score"] - t["recomputed_score"]) for t in turns
             if t["logged_score"] is not None and t["recomputed_score"] is not None]
    log(f"{name} reward={reward} {meta['failure_types']} turns={len(turns)} "
        f"agent={sum(len(x) for x in arrays['agent_pos'])} ctx={sum(len(x) for x in arrays['ctx_pos'])} "
        f"trigger|diff|max={max(diffs) if diffs else float('nan'):.3f} {time.time() - started:.0f}s")
    return meta


# ----------------------------------------------------------------------------- main


def load_model(model_dir: str, device: str):
    from transformers import AutoTokenizer, Qwen3_5Config, Qwen3_5ForCausalLM

    tokenizer = AutoTokenizer.from_pretrained(model_dir)
    text = Qwen3_5Config.from_pretrained(model_dir).text_config
    model = Qwen3_5ForCausalLM.from_pretrained(
        model_dir, config=text, dtype=torch.bfloat16 if device == "cuda" else torch.float32,
        key_mapping={r"^model\.language_model\.": "model."}).to(device).eval()
    return tokenizer, model


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model-dir", required=True)
    ap.add_argument("--lens", nargs="+", required=True, help="name=path; the first is the main lens")
    ap.add_argument("--sim-root", type=Path, required=True)
    ap.add_argument("--tel-root", type=Path, required=True)
    ap.add_argument("--domains", nargs="+", default=["airline", "retail"])
    ap.add_argument("--conds", nargs="+", default=["detect", "fitx"])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--trigger", help="vocab trigger spec (main lens): recompute the logged decision score")
    ap.add_argument("--gpu-uuid", help="refuse to run unless cuda:0 has this UUID prefix")
    ap.add_argument("--shard", help="i/n: build only episodes with md5(name) %% n == i (parallel builders)")
    ap.add_argument("--chunk", type=int, default=4096)
    ap.add_argument("--offload", action="store_true", help="keep the Jacobians on the CPU")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--smoke-tail", type=int, help="smoke test: keep only the last N prompt tokens per turn")
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()

    if args.device == "cuda":
        uuid = str(torch.cuda.get_device_properties(0).uuid)
        if args.gpu_uuid and (os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or args.gpu_uuid not in uuid):
            log(f"wrong GPU {uuid}, expected {args.gpu_uuid}; exiting")
            return 2
        log(f"on GPU {uuid} {torch.cuda.get_device_name(0)}")
    tokenizer, model = load_model(args.model_dir, args.device)
    reader = Reader(model, load_lenses(args.lens), offload=args.offload,
                    j_dtype=torch.float32 if args.device == "cuda" else torch.float32)
    roles = Roles(tokenizer)
    trigger = None
    if args.trigger:
        sys.path.insert(0, str(Path(args.trigger).resolve().parents[2] / "src"))
        from jlens_causal.vocab_trigger import TriggerSpec

        trigger = TriggerSpec.load(args.trigger)
    done = 0
    for domain, cond, task, sim, tel in episodes(args.sim_root, args.tel_root, args.domains, args.conds):
        name = episode_name(domain, cond, task, sim)
        if args.shard:
            import hashlib
            spec, _, salt = args.shard.partition(":")
            si, sn = (int(x) for x in spec.split("/"))
            if int(hashlib.md5((name + salt).encode()).hexdigest(), 16) % sn != si:
                continue
        if (args.out / f"{name}.json").is_file() or (args.out / ".done" / name).is_file():
            continue
        build_episode(reader, roles, domain, cond, task, sim, tel, args.out, chunk=args.chunk,
                      trigger=trigger, smoke_tail=args.smoke_tail,
                      extra_meta={"model_dir": args.model_dir, "lens_paths": args.lens})
        (args.out / ".done").mkdir(exist_ok=True)
        (args.out / ".done" / name).write_text("")
        done += 1
        if args.limit and done >= args.limit:
            break
    log(f"built {done} episodes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

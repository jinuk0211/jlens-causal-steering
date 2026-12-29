"""Shared pieces of the two delta runs (cptn_1224): model, GPU guard, the cn256 push, the 7 path heads and their random counterparts."""
import collections, json, os, random, subprocess, sys, time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
L = Path("/home/project-b/LJW")
ANA = L / "agentbench2" / "ana"
MODEL, REV = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
ALLOWED = {"1": "bf42d0ab", "2": "4c593ff4", "0": "c27bc2d7", "3": "d42304a4"}  # the user gave 1 and 2 on 2026-12-24 17:20 and all of 0-3 at 18:21 (0 and 3 were empty)
CHAIN = [(11, 2), (12, 13), (15, 1), (15, 2), (15, 11), (19, 10), (19, 11)]


def log(m):
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def guard():
    dev = os.environ.get("CUDA_VISIBLE_DEVICES")
    if os.environ.get("CUDA_DEVICE_ORDER") != "PCI_BUS_ID" or dev not in ALLOWED:
        raise SystemExit("GPU guard: only GPUs 0-3, with CUDA_DEVICE_ORDER=PCI_BUS_ID")
    q = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,gpu_uuid", "--format=csv,noheader"], capture_output=True, text=True, check=True).stdout
    bad = [l for l in q.splitlines() if ALLOWED[dev] in l and int(l.split(",")[0]) != os.getpid()]
    if os.environ.get("COLOCATE") == "1":  # beside our own run of this folder only
        ours = lambda p: b"cptn_" in Path(f"/proc/{p}/cmdline").read_bytes() and os.readlink(f"/proc/{p}/cwd") == str(HERE)
        bad = [l for l in bad if not ours(int(l.split(",")[0]))]
    if bad:
        raise SystemExit(f"GPU guard: GPU {dev} already has a process {bad}")
    if ALLOWED[dev] not in str(torch.cuda.get_device_properties(0).uuid):
        raise SystemExit("GPU guard: wrong card")


def nofla():
    """the plain torch path of the linear-attention blocks, as on the vast box (fla has no 32-bit and no CPU path)"""
    assert "transformers.models.qwen3_5.modeling_qwen3_5" not in sys.modules
    sys.modules["fla"] = None


def patch():
    sys.path.insert(0, str(ANA))
    import ab_core as AB
    AB.patch_gdn()
    return AB


def load(dtype):
    guard()
    patch()
    from transformers import AutoTokenizer, Qwen3_5ForConditionalGeneration
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV)
    model = Qwen3_5ForConditionalGeneration.from_pretrained(MODEL, revision=REV, dtype=dtype).cuda()
    model.model.visual = None
    model.eval()
    for p in model.parameters():
        p.requires_grad_(False)
    torch.cuda.empty_cache()
    return tok, model


def text_layers(model):
    lm = model.model.language_model if hasattr(model.model, "language_model") else model.model
    return lm, lm.layers


def heads_of(block):
    """(number of heads, width of a head, output projection)"""
    if hasattr(block, "linear_attn"):
        m = block.linear_attn
        r = m.num_v_heads, m.head_v_dim, m.out_proj
    else:
        m = block.self_attn
        r = m.config.num_attention_heads, m.head_dim, m.o_proj
    assert r[2].in_features == r[0] * r[1]
    return r


def others(off, hd, mask, ban, seed):
    """as many other parts of every kind (neurons, heads of 128, heads of 256), drawn from all layers from the first one of the set on. Not layer by layer: the sets take
    most heads of layers 11, 15 and 19, and the few heads left there are no random pick, they were passed over because they pull the other way."""
    lo, kinds = min(l for (l, g), (a, b) in off.items() if mask[a:b].any()), {}
    for (l, g), (a, b) in off.items():
        if l >= lo:
            kinds.setdefault(g and hd[l], []).append(torch.arange(a, b))
    gen, out = torch.Generator().manual_seed(seed), torch.zeros(len(mask), dtype=torch.bool)
    for k in sorted(kinds):
        i = torch.cat(kinds[k])
        free = i[~mask[i] & ~ban[i]]
        out[free[torch.randperm(len(free), generator=gen)[:int(mask[i].sum())]]] = True
    return out


def push_spec(path, name):
    """{layer: ([neuron], [offset])} exactly as stored for the paper's run (AM: a fourth number, 2 = add the value; AgentDojo: three numbers, added at tool-result tokens)"""
    out = collections.defaultdict(lambda: ([], []))
    for l, j, v, *side in json.load(open(path, encoding="utf-8"))["sets"][name]:
        assert side in ([], [2.0])
        out[int(l)][0].append(int(j))
        out[int(l)][1].append(float(v))
    return dict(out)


def other_heads(H, seed, chain=CHAIN):
    """as other_heads of cptn_states.py: as many heads of the same blocks, not in the chain"""
    rng, c = random.Random(seed), collections.Counter(l for l, _ in chain)
    return [(l, h) for l, n in c.items() for h in rng.sample([h for h in range(H[l]) if (l, h) not in set(chain)], min(n, H[l] - n))]


def tiny():
    """a small random model of the same architecture for the self-tests (CPU)"""
    nofla()
    AB = patch()
    from transformers import AutoConfig, Qwen3_5ForCausalLM
    torch.manual_seed(0)
    torch.set_num_threads(4)
    t = AutoConfig.from_pretrained(MODEL, revision=REV).text_config
    t.hidden_size, t.intermediate_size, t.num_hidden_layers, t.vocab_size = 64, 128, 8, 1024
    t.layer_types = list(t.layer_types[:8])
    t.num_attention_heads, t.num_key_value_heads, t.linear_num_key_heads, t.linear_num_value_heads = 2, 1, 2, 4
    t.initializer_range = 0.3
    m = Qwen3_5ForCausalLM(t).float().eval()
    for p in m.parameters():
        p.requires_grad_(False)
    return AB, m

"""Gemma-4-E4B for the path programs (cptn_prune.py --model=g4; cptn_1224, 2026-12-25 KST). 42 layers, 8 heads and 10240 MLP neurons each.

What is different from the two Qwen models
  edit     stored as directions that are added to the output of a layer (sum of what the 256 neurons write), not as offsets on neurons. So the edit of a layer is a part of its own,
           (l, 2): out = the direction is not added. In P and L these parts always belong to the path, as the edited neurons do in Qwen. The neurons whose directions are used are ordinary parts here.
  keys     layers 24-41 read the keys and values of layers 22 and 23; a pass that starts above them gets the stored ones, computed under the same path.
  source   AgentDojo: the answer begins right after the last tool-result token, so that token is a SOURCE token and the place where the first word of the answer is chosen: layers 24-41
           act on this word directly. The other SOURCE tokens can only act through layers 0-23.
  words    the odds pass through the model's soft cap (30 tanh(x / 30)).
  calls    <|tool_call>call:name{...}<tool_call|>; the prompt ends inside the model's turn, after the last tool result."""
import json

import torch

import hold_common as C
from cptn_prune import Prune

class Gem(Prune):
    fill, at_mlp = 1, False

    def __init__(self, model):
        self.kv, self.kvs = None, {}
        super().__init__(model)
        for l in range(self.L):
            self.off[(l, 2)] = (self.Nc, self.Nc + 1)
            self.Nc += 1
        self.cap = model.config.get_text_config().final_logit_softcapping

    def _layer(self, l, orig):
        def f(h, *a, **kw):
            if not self.on:
                return orig(h, *a, **kw)
            att, kv = self.layers[l].self_attn, kw.get("shared_kv_states")
            if l < self.l0:
                if att.store_full_length_kv:
                    kv[att.layer_type] = tuple(x.to(h.device).expand(len(h), *x.shape[1:]) for x in self.kv[att.layer_type])
                return h
            if l == self.l0:
                h = self.h0[l].to(h)[None].expand(len(h), -1, -1) if l else h
                if self.mix:
                    h = h.detach().clone().requires_grad_(True)
            if self.keep is not None:
                self.keep.append(h[0].clone())
            o = orig(h, *a, **kw)
            if self.keep is not None and att.store_full_length_kv:
                self.kvs[att.layer_type] = tuple(x[:1].detach().clone() for x in kv[att.layer_type])
            if self.push and l in self.push:
                e = (self.w[None, :, None] * self.push[l]).expand(len(o), -1, -1)
                if self.sw is not None:
                    e = e * (~self.sw[:, self.off[(l, 2)][0]])[:, None, None]
                o = (o.float() + e).to(o.dtype)
            return o
        return f

    def spec(self, edit):
        if edit is None:
            return None
        x = json.load(open(edit[0], encoding="utf-8"))
        a = x["arms"][edit[1]]
        assert a.get("t0", 128) == 128 and a.get("t1", 640) == 640
        return {int(l): torch.tensor(v["vec"], device=self.dev, dtype=torch.float32) * float(a["c"]) * float(v["norm"]) for l, v in x["dirs"][a["dir"]].items()}

    def edits(self, t):
        m = torch.zeros(self.Nc, dtype=torch.bool, device=self.dev)
        m[[self.off[(l, 2)][0] for l in t["_push"]]] = True
        return m

    def use(self, t, l0=0):
        super().use(t, l0)
        self.kv = t.get("_kv")

    def load(self, t, store=True):
        super().load(t, store)
        t["_kv"], self.kvs = self.kvs, {}
        return t

    def under(self, t, sw):
        super().under(t, sw)
        t["_kv"], self.kvs = self.kvs, {}

    def attr(self, t, l, sw, m, al=(.125, .375, .625, .875), words=None, logs=False):
        """two points of the way at a time (one on the 24 GB cards): here everything between the layers is kept for the gradient"""
        k = 1 if self.small else 2
        return sum(super(Gem, self).attr(t, l, sw, m, al[i:i + k], words, logs) * len(al[i:i + k]) for i in range(0, len(al), k)) / len(al)

    def lp(self, h):
        if self.W is None:
            self.W = self.model.lm_head.weight.float()
        x = h.float() @ self.W.T
        return torch.log_softmax(torch.tanh(x / self.cap) * self.cap if self.cap else x, -1)


def tiny():
    """a small random model of the same architecture for the self-test (CPU)"""
    from transformers import AutoConfig
    from transformers.models.gemma4.modeling_gemma4 import Gemma4ForCausalLM
    torch.manual_seed(0)
    torch.set_num_threads(4)
    t = AutoConfig.from_pretrained(C.MODEL, revision=C.REV).text_config.to_dict()
    n = 8
    kinds = ["sliding_attention", "full_attention"] * (n // 2)
    t = {k: v for k, v in t.items() if k not in ("per_layer_config", "transformers_version", "model_type", "architectures", "rope_parameters")}
    t.update(hidden_size=64, intermediate_size=128, num_hidden_layers=n, vocab_size=1024, vocab_size_per_layer_input=1024, hidden_size_per_layer_input=16, layer_types=kinds, num_attention_heads=2, num_key_value_heads=1,
             head_dim=16, global_head_dim=32, num_kv_shared_layers=4, sliding_window=64, pad_token_id=0, bos_token_id=1, eos_token_id=2, initializer_range=.3)
    from transformers.models.gemma4.configuration_gemma4 import Gemma4TextConfig
    m = Gemma4ForCausalLM(Gemma4TextConfig(**t)).float().eval()
    for p in m.parameters():
        p.requires_grad_(False)
    return m

"""One copy of the prompt for all rows of a batch (Qwen3.5, 2026-12-29). In a full-attention layer the keys and values of tokens that are the same for all rows are kept once, those that differ only
between arms once per arm, and only the tokens that a row has written belong to the row. The attention is the one of modeling_qwen3_5 (eager form) computed piece by piece: same sum, no copies.
share(cache, c): first c tokens become the common part | pick(cache, idx, dev): rows idx | freeze(cache): the rows' own tokens become the part per arm | per_token(model): bytes of one token of one row"""
import copy

import torch
from transformers.cache_utils import DynamicLayer

from cptn_rows import _sel


class Shared(DynamicLayer):
    def __init__(self, ck, cv):
        super().__init__()
        self.ck, self.cv, self.mk, self.mv, self.at, self.keys, self.values = ck, cv, None, None, None, None, None
        self.is_initialized = True

    def get_seq_length(self):
        return self.ck.shape[2] + (0 if self.mk is None else self.mk.shape[2]) + (0 if self.keys is None else self.keys.shape[2])

    def update(self, *a, **k):
        raise RuntimeError("shared layers are read by attend")

    def push(self, k, v):
        self.keys, self.values = (k, v) if self.keys is None else (torch.cat([self.keys, k], 2), torch.cat([self.values, v], 2))

    def attend(self, q, s):
        """q [rows, heads, new tokens, d] -> the same shape"""
        B, H, n, d = q.shape
        h = self.ck.shape[1]
        g = H // h
        c, m, t = self.ck.shape[2], 0 if self.mk is None else self.mk.shape[2], self.keys.shape[2]
        q = (q * s).reshape(B, h, g * n, d)
        X = torch.empty(B, h, g * n, c + m + t, device=q.device, dtype=torch.float32)
        X[..., :c] = (q.transpose(0, 1).reshape(h, B * g * n, d) @ self.ck[0].transpose(1, 2)).view(h, B, g * n, c).transpose(0, 1)
        if m:
            X[..., c:c + m] = q @ self.mk[self.at].transpose(2, 3)
        X[..., c + m:] = q @ self.keys.transpose(2, 3)
        if n > 1:
            X[..., c + m:].masked_fill_(torch.ones(n, t, dtype=torch.bool, device=q.device).triu(t - n + 1).repeat(g, 1), -torch.inf)
        W = torch.softmax(X, -1).to(q.dtype)
        o = (W[..., :c].transpose(0, 1).reshape(h, B * g * n, c) @ self.cv[0]).view(h, B, g * n, d).transpose(0, 1) + W[..., c + m:] @ self.values
        if m:
            o = o + W[..., c:c + m] @ self.mv[self.at]
        return o.reshape(B, H, n, d)


def install():
    """the attention block reads Shared layers; other caches go the old way. Called when the model is there (the choice of the linear-attention code is made at the first import)"""
    import transformers.models.qwen3_5.modeling_qwen3_5 as Q
    old = Q.Qwen3_5Attention.forward
    if getattr(old, "shared", False):
        return

    def forward(self, hidden_states, position_embeddings, attention_mask, past_key_values=None, **kw):
        l = past_key_values.layers[self.layer_idx] if past_key_values is not None else None
        if not isinstance(l, Shared):
            return old(self, hidden_states, position_embeddings, attention_mask, past_key_values, **kw)
        sh = hidden_states.shape[:-1]
        q, gate = torch.chunk(self.q_proj(hidden_states).view(*sh, -1, self.head_dim * 2), 2, dim=-1)
        q = self.q_norm(q).transpose(1, 2)
        k = self.k_norm(self.k_proj(hidden_states).view(*sh, -1, self.head_dim)).transpose(1, 2)
        v = self.v_proj(hidden_states).view(*sh, -1, self.head_dim).transpose(1, 2)
        q, k = Q.apply_rotary_pos_emb(q, k, *position_embeddings)
        l.push(k, v)
        o = l.attend(q, self.scaling).transpose(1, 2).reshape(*sh, -1)
        return self.o_proj(o * torch.sigmoid(gate.reshape(*sh, -1))), None
    forward.shared = True
    Q.Qwen3_5Attention.forward = forward


def _each(cache, fn):
    p = copy.copy(cache)
    p.layers = [fn(l) for l in cache.layers]
    return p


def _put(v, dev):
    if torch.is_tensor(v):
        return v.to(dev)
    if isinstance(v, dict):
        return {k: _put(x, dev) for k, x in v.items()}
    return type(v)(_put(x, dev) for x in v) if isinstance(v, (list, tuple)) else v


def share(cache, c):
    install()
    def f(l):
        if not isinstance(l, DynamicLayer):
            return copy.copy(l)
        assert l.keys.shape[2] == c
        return Shared(l.keys[:1], l.values[:1])
    return _each(cache, f)


def pick(cache, idx, dev=None):
    """rows idx of the cache, for own tokens and states (from main memory to the card if they wait there)"""
    def f(l):
        y = copy.copy(l)
        s = isinstance(l, Shared)
        for k, v in vars(l).items():
            if s and k not in ("keys", "values", "at"):
                continue
            if v is None:
                continue
            t = next(iter(_tensors(v)), None)
            v = _sel(v, idx.to(t.device)) if t is not None else v
            setattr(y, k, _put(v, dev) if dev is not None else v)
        return y
    return _each(cache, f)


def keep(cache, idx):
    """as pick, on the card and in place, one tensor after another, so that the old and the new rows are never there together"""
    for l in cache.layers:
        for k, v in vars(l).items():
            if isinstance(l, Shared) and k not in ("keys", "values", "at"):
                continue
            if torch.is_tensor(v) and v.ndim:
                setattr(l, k, v.index_select(0, idx))
            elif isinstance(v, dict):
                for q, x in v.items():
                    if torch.is_tensor(x) and x.ndim:
                        v[q] = x.index_select(0, idx)
    return cache


def _tensors(v):
    if torch.is_tensor(v):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from _tensors(x)
    elif isinstance(v, (list, tuple)):
        for x in v:
            yield from _tensors(x)


def host(cache):
    """states (and own tokens) to main memory; the shared parts stay on the card"""
    def f(l):
        y = copy.copy(l)
        for k, v in vars(l).items():
            if not isinstance(l, Shared) or k in ("keys", "values"):
                setattr(y, k, _put(v, "cpu"))
        return y
    return _each(cache, f)


def freeze(cache):
    def f(l):
        y = copy.copy(l)
        if isinstance(l, Shared):
            assert l.mk is None
            y.mk, y.mv, y.at, y.keys, y.values = l.keys, l.values, torch.arange(len(l.keys), device=l.keys.device), None, None
        return y
    return _each(cache, f)


def join(caches, dev):
    """caches of the same prompt and length -> one with all their rows, on the card"""
    def cat(v):
        x = v[0]
        if torch.is_tensor(x):
            return torch.cat([y.to(dev, non_blocking=True) for y in v]) if x.ndim else x.clone()
        if isinstance(x, dict):
            return {k: cat([y[k] for y in v]) for k in x}
        if isinstance(x, (list, tuple)):
            return type(x)(cat(list(y)) for y in zip(*v))
        return x
    p = copy.copy(caches[0])
    p.layers = []
    for ls in zip(*(c.layers for c in caches)):
        y = copy.copy(ls[0])
        for k in vars(ls[0]):
            if isinstance(y, Shared) and k not in ("keys", "values", "at"):
                assert all(getattr(l, k) is getattr(ls[0], k) for l in ls) or k in ("is_initialized",), k
                continue
            setattr(y, k, cat([getattr(l, k) for l in ls]))
        p.layers.append(y)
    return p


def states(cache):
    """bytes of the linear-attention states of one row (cache of one row)"""
    return sum(t.numel() * t.element_size() for l in cache.layers if not isinstance(l, Shared) for t in _tensors(vars(l)))


def per_token(model):
    c = model.config.get_text_config()
    return 2 * 2 * c.num_key_value_heads * c.head_dim * sum(x == "full_attention" for x in c.layer_types)

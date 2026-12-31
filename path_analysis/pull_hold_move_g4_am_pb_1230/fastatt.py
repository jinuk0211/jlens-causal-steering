"""One new token per row: the heads that share keys and values are asked together, so that these are read once and not copied for every head. Same numbers as the attention of transformers"""
import torch
import torch.nn.functional as F
from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS as A

OLD = A["sdpa"]


def one(module, q, k, v, mask, dropout=0.0, scaling=None, **kw):
    g = getattr(module, "num_key_value_groups", 1)
    B, H, n, d = q.shape
    if n != 1 or g < 2 or torch.is_grad_enabled() or kw.get("position_bias") is not None or k.shape[1] * g != H:
        return OLD(module, q, k, v, mask, dropout=dropout, scaling=scaling, **kw)
    return F.scaled_dot_product_attention(q.reshape(B, H // g, g, d), k, v, attn_mask=mask, scale=scaling).reshape(B, 1, H, d), None


def on(yes=True):
    A["sdpa"] = one if yes else OLD

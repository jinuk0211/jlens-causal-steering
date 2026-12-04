"""J5 (5-layer J-lens design; probe/j5 step 1, 2, 2b; labelled amendment "J5 direction = J-Servo native margin direction").

Gate (pre-registered, h-04 11-19 00:3x): at the decision point (last prompt token) the refusal mass of layer l is
log softmax mass of the refusal tokens in the J-lens readout W_U Norm(J_l h_l); score = mean over the spec's gate layers of
(mass_l - mu_l) / sd_l (mu, sd over the 37 airline TRAIN good writes); the gate fires when score >= tau (good-write 70th pct).
Veto (second pass, write turns only): the first pass's tokens before its first "<tool_call>" are teacher-forced; at the position
that predicts that opener, the minimum alpha (bisection, alpha <= dose_cap, else abstain) along
normalize(J_L^T (W_U[best non-opener] - W_U[opener])) makes best non-opener - opener >= target_margin in the final logits; greedy
decoding continues and the edit is re-applied at up to ``reapply`` later openers.  Identical to probe/j5/j5_step2b.py.
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Any, Callable, Optional, Sequence

READ_PREFIXES = ("get_", "search_", "list_", "calculate", "think")


def load_spec(path: str | Path) -> dict[str, Any]:
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("gate_layers", "refusal_ids", "mu", "sd", "tau", "control_layer", "target_margin", "dose_cap", "reapply"):
        if key not in spec:
            raise ValueError(f"J5 spec is missing {key}")
    if not (len(spec["gate_layers"]) == len(spec["mu"]) == len(spec["sd"])):
        raise ValueError("J5 spec gate_layers / mu / sd lengths differ")
    if float(spec["dose_cap"]) <= 0 or not math.isfinite(float(spec["target_margin"])):
        raise ValueError("J5 spec needs a positive dose_cap and a finite target_margin")
    return spec


def is_write(name: str) -> bool:
    return not str(name).startswith(READ_PREFIXES)


def gate_score(captured: dict[int, Any], lens: Any, head: Any, spec: dict[str, Any]) -> dict[str, Any]:
    """captured: decision-point residual (any dtype) per gate layer."""
    import torch

    masses, zs = {}, []
    ref = None
    for i, layer in enumerate(spec["gate_layers"]):
        hidden = captured[int(layer)].float().reshape(-1)
        moved = lens.transport(hidden, int(layer)) if int(layer) in lens.jacobians else hidden
        normed = head.norm(moved).reshape(-1)
        unembed = head.unembed
        normed = normed.to(unembed.device)
        logits = torch.cat([unembed[s:s + 16384].to(torch.float32) @ normed for s in range(0, int(unembed.shape[0]), 16384)])
        if ref is None:
            ref = torch.as_tensor([int(t) for t in spec["refusal_ids"]], device=logits.device)
        mass = float(torch.logsumexp(logits[ref], 0) - torch.logsumexp(logits, 0))
        masses[str(layer)] = mass
        zs.append((mass - float(spec["mu"][i])) / float(spec["sd"][i]))
    score = float(sum(zs) / len(zs))
    return {"gate_layers": list(spec["gate_layers"]), "refusal_mass": masses, "z": [round(z, 4) for z in zs],
            "score": score, "tau": float(spec["tau"]), "fired": score >= float(spec["tau"])}


def veto_rewrite(
    *,
    model: Any,
    block: Any,
    lens: Any,
    head: Any,
    spec: dict[str, Any],
    prompt_ids: Sequence[int],
    first_completion: Sequence[int],
    opener_id: int,
    eos_ids: set[int],
    max_new_tokens: int,
    chunk: int = 4096,
    context: Optional[Callable[[], Any]] = None,
) -> Optional[dict[str, Any]]:
    """Second pass of a gated write turn.  Returns None when the first pass has no opener; else the new completion (the
    teacher-forced part included; None when the first site abstains, i.e. keep the first pass) and one control record per
    site."""
    import contextlib

    import torch

    first = list(first_completion)
    if opener_id not in first:
        return None
    op = first.index(opener_id)
    layer = int(spec["control_layer"])
    cap = float(spec["dose_cap"])
    margin_target = float(spec["target_margin"])
    reapply = int(spec["reapply"])
    steps = int(spec.get("bisection_steps", 8))
    device = next(model.parameters()).device
    jac = lens.jacobians[layer].float()
    unembed = head.unembed
    edit: dict[str, Any] = {"delta": None}

    def hook(module: Any, args: Any, output: Any) -> Any:  # noqa: ARG001
        if edit["delta"] is None:
            return output
        hidden = (output[0] if isinstance(output, tuple) else output).clone()
        hidden[:, -1, :] = hidden[:, -1, :] + edit["delta"].to(hidden.dtype)
        return (hidden, *output[1:]) if isinstance(output, tuple) else hidden

    ctx = context or contextlib.nullcontext

    def prefill(ids: Sequence[int]) -> Any:
        cache = None
        with torch.no_grad(), ctx():
            for s in range(0, len(ids), chunk):
                cache = model(input_ids=torch.tensor([list(ids[s:s + chunk])], device=device), past_key_values=cache,
                              use_cache=True, logits_to_keep=1).past_key_values
        return cache

    def step(cache: Any, token: int, delta: Any = None) -> tuple[Any, Any]:
        edit["delta"] = delta
        try:
            with torch.no_grad(), ctx():
                out = model(input_ids=torch.tensor([[int(token)]], device=device), past_key_values=cache, use_cache=True,
                            logits_to_keep=1)
        finally:
            edit["delta"] = None
        return out.logits[0, -1].float(), out.past_key_values

    def margin(logits: Any) -> tuple[float, int]:
        other = logits.clone()
        other[opener_id] = -float("inf")
        return float(other.max() - logits[opener_id]), int(other.argmax())

    def controlled(ids: Sequence[int]) -> tuple[Optional[float], Any, Any, dict[str, Any]]:
        base = prefill(ids[:-1])
        lg0, _ = step(copy.deepcopy(base), ids[-1])
        pre, best = margin(lg0)
        info: dict[str, Any] = {"position": len(ids) - 1, "pre_margin": pre, "best_other": best}
        if pre >= margin_target:
            return 0.0, None, base, dict(info, alpha=0.0, post_margin=pre)
        w = jac.T @ (unembed[best].float().cpu() - unembed[opener_id].float().cpu())
        w = (w / w.norm()).to(device)

        def at(alpha: float) -> float:
            return margin(step(copy.deepcopy(base), ids[-1], alpha * w)[0])[0]

        if at(cap) < margin_target:
            return None, None, base, dict(info, alpha=None, post_margin=None, reason="dose_cap_exceeded")
        lo, hi = 0.0, cap
        for _ in range(steps):
            mid = (lo + hi) / 2
            if at(mid) >= margin_target:
                hi = mid
            else:
                lo = mid
        return hi, w, base, dict(info, alpha=hi, post_margin=at(hi))

    handle = block.register_forward_hook(hook)
    try:
        rounds: list[dict[str, Any]] = []
        new: list[int] = []
        cur = list(prompt_ids) + first[:op]
        budget = max(1, int(max_new_tokens) - op)

        def start(ids: Sequence[int], rnd: int) -> tuple[Any, Any]:
            alpha, w, base, info = controlled(ids)
            rounds.append(dict(info, round=rnd))
            return step(base, ids[-1], alpha * w if alpha else None)

        n_round = 0
        logits, cache = start(cur, n_round)
        if rounds[0]["alpha"] is None:  # abstain at the first site: keep the first pass (step 2b reproduced it 30/30)
            return {"completion": None, "teacher_forced": op, "rounds": rounds, "abstained": True, "edited": False}
        while len(new) < budget:
            nxt = int(torch.argmax(logits))
            if nxt == opener_id and new and n_round < reapply and rounds[-1]["alpha"] is not None:
                n_round += 1
                logits, cache = start(cur, n_round)
                nxt = int(torch.argmax(logits))
            new.append(nxt)
            cur.append(nxt)
            if nxt in eos_ids:
                break
            logits, cache = step(cache, nxt)
    finally:
        handle.remove()
    return {"completion": first[:op] + new, "teacher_forced": op, "rounds": rounds,
            "abstained": rounds[0]["alpha"] is None, "edited": any(r.get("alpha") for r in rounds)}

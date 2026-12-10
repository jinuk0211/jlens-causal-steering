"""Text generation with the locally loaded J-lens agent model (no API).

``--user-llm localhf/<anything>`` routes the user simulator here: it renders the
user simulator's (role-flipped) conversation with the model's chat template and
decodes with the *same* weights the jlens_hf_agent already loaded, so a single
GPU serves both sides.  Greedy by default; ``temperature`` > 0 in the user LLM
args samples, seeded per trial and per conversation state.  Agent interventions are installed only inside the
agent's own ``generate`` call (context managers), so user turns are never
steered.  Thinking is disabled, matching the agent's template kwargs.
"""

from __future__ import annotations

import time
import zlib
from typing import Any, Optional

from tau2.data_model.message import AssistantMessage, Message
from tau2.environment.tool import Tool

PREFIX = "localhf/"
_DEFAULT_MAX_NEW_TOKENS = 1024


def is_local_hf(model: str) -> bool:
    return model.startswith(PREFIX)


def _plain_messages(litellm_messages: list[dict[str, Any]]) -> list[dict[str, str]]:
    plain = []
    for message in litellm_messages:
        role = message.get("role")
        if role not in {"system", "user", "assistant"}:
            raise ValueError(f"local user simulator cannot render role {role!r}")
        content = message.get("content") or ""
        if isinstance(content, list):  # content parts
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        plain.append({"role": role, "content": content})
    return plain


def _tool_messages(litellm_messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    import json

    out = []
    for message in litellm_messages:
        role = message.get("role")
        if role not in {"system", "user", "assistant", "tool"}:
            raise ValueError(f"local user simulator cannot render role {role!r}")
        content = message.get("content") or ""
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        item: dict[str, Any] = {"role": role, "content": content}
        if role == "assistant" and message.get("tool_calls"):
            item["tool_calls"] = [{"name": tc.get("function", {}).get("name") or tc["name"],
                                   "arguments": json.loads(tc["function"]["arguments"]) if tc.get("function") else (tc.get("arguments") or {})}
                                  for tc in message["tool_calls"]]
        out.append(item)
    return out


def _generate_remote(url: str, model: str, messages: list[Message], tools: Optional[list[Tool]] = None, **kwargs: Any) -> AssistantMessage:
    """``localhf/server:http://host:port/<tag>``: the user model runs in a shared server
    (reserve/usersim/server.py) with the same decoding rules as the in-process path."""
    import json
    import urllib.request
    from urllib.parse import urlsplit

    from tau2.utils.llm_utils import to_litellm_messages

    parts = urlsplit(url)
    payload = {
        "messages": _tool_messages(to_litellm_messages(messages)) if tools else _plain_messages(to_litellm_messages(messages)),
        "max_new_tokens": int(kwargs.get("max_tokens") or kwargs.get("max_new_tokens") or _DEFAULT_MAX_NEW_TOKENS),
        "temperature": float(kwargs.get("temperature") or 0.0),
        "top_p": float(kwargs.get("top_p") or 1.0),
        "seed": int(kwargs.get("seed") or 0),
    }
    if tools:
        payload["tools"] = [tool.openai_schema for tool in tools]
    # shared secret for the PC-side Claude user proxy (ignored by the 9B server)
    import os
    _tok = "/home/project-b/LJW/tau2-steer/reserve/usersim/claude_token"
    if os.path.isfile(_tok):
        payload["token"] = open(_tok).read().strip()
    request = urllib.request.Request(
        f"{parts.scheme}://{parts.netloc}/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=900) as response:
        out = json.loads(response.read())
    if "error" in out:
        raise RuntimeError(f"user simulator server: {out['error']}")
    tool_calls = None
    if out.get("tool_calls"):
        from tau2.data_model.message import ToolCall

        tool_calls = [ToolCall(id=tc["id"], name=tc["name"], arguments=tc.get("arguments") or {}) for tc in out["tool_calls"]]
    return AssistantMessage(
        role="assistant",
        content=out["content"],
        tool_calls=tool_calls,
        cost=0.0,
        usage={"prompt_tokens": out["prompt_tokens"], "completion_tokens": out["completion_tokens"]},
        raw_data={"provider": "local_hf_user_server", "model": out.get("model", model)},
        generation_time_seconds=time.perf_counter() - started,
    )


def generate_local_hf(
    model: str,
    messages: list[Message],
    tools: Optional[list[Tool]] = None,
    **kwargs: Any,
) -> AssistantMessage:
    import torch

    from tau2.agent.jlens_backend import shared_bundle
    from tau2.utils.llm_utils import to_litellm_messages

    name = model[len(PREFIX):]
    if name.startswith("server:"):
        return _generate_remote(name[len("server:"):], model, messages, tools=tools, **kwargs)
    if tools:
        raise ValueError("the local user simulator does not support user tools")
    bundle = shared_bundle()
    tokenizer, hf_model = bundle.tokenizer, bundle.model
    text = tokenizer.apply_chat_template(
        _plain_messages(to_litellm_messages(messages)),
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    input_ids = tokenizer(text, return_tensors="pt", add_special_tokens=False).input_ids
    input_ids = input_ids.to(hf_model.device)
    end_ids = [tokenizer.convert_tokens_to_ids("<|im_end|>")]
    if tokenizer.eos_token_id is not None:
        end_ids.append(tokenizer.eos_token_id)
    max_new = int(kwargs.get("max_tokens") or kwargs.get("max_new_tokens") or _DEFAULT_MAX_NEW_TOKENS)
    temperature = float(kwargs.get("temperature") or 0.0)
    sampling: dict[str, Any] = {"do_sample": False}
    if temperature > 0.0:
        # Seeded by the trial seed (set_seed) and the exact prompt: different trials
        # sample different users, while conditions that reach an identical
        # conversation state get the identical user reply (paired comparisons).
        seed = (int(kwargs.get("seed") or 0) * 1_000_003 + zlib.crc32(text.encode())) % (2**63)
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        sampling = {"do_sample": True, "temperature": temperature,
                    "top_p": float(kwargs.get("top_p") or 1.0)}
    started = time.perf_counter()
    with torch.no_grad():
        output = hf_model.generate(
            input_ids=input_ids,
            attention_mask=torch.ones_like(input_ids),
            max_new_tokens=max_new,
            eos_token_id=end_ids,
            pad_token_id=end_ids[0],
            **sampling,
        )
    completion = output[0, input_ids.shape[1] :].tolist()
    content = tokenizer.decode(completion, skip_special_tokens=True).strip()
    return AssistantMessage(
        role="assistant",
        content=content,
        cost=0.0,
        usage={
            "prompt_tokens": int(input_ids.shape[1]),
            "completion_tokens": len(completion),
        },
        raw_data={"provider": "local_hf_user", "model": model},
        generation_time_seconds=time.perf_counter() - started,
    )

"""Selection, exact-token replay, and semantic boundaries for ToolAlignTraceV1."""

from __future__ import annotations

import json
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence


TRACE_SCHEMA = "ToolAlignTraceV1"
TRACE_VERSION = 1


@dataclass(frozen=True)
class SelectedStep:
    trace_path: Path
    trace: dict[str, Any]
    document: dict[str, Any]
    step: dict[str, Any]

    @property
    def key(self) -> str:
        benchmark = self.trace["benchmark"]
        return (
            f"{self.trace['traceId']}/doc-{self.document['docIndex']}/"
            f"step-{self.step['stepIndex']}"
        )


@dataclass(frozen=True)
class TokenSpan:
    label: str
    kind: str
    start: int
    end: int
    text: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "kind": self.kind,
            "start": self.start,
            "end": self.end,
            "text": self.text,
        }


@dataclass(frozen=True)
class RenderedReplay:
    display_text: str
    prompt_text: str
    completion_text: str
    token_ids: tuple[int, ...]
    prompt_token_ids: tuple[int, ...]
    completion_token_ids: tuple[int, ...]
    messages: tuple[dict[str, str], ...]
    source: str
    token_trace: dict[str, Any] | None

    @property
    def completion_start(self) -> int:
        return len(self.prompt_token_ids)


class ExactInputModel:
    """LensModel adapter that refuses to truncate recorded token IDs."""

    def __init__(self, model: Any, token_ids: Sequence[int], torch: Any) -> None:
        self._model = model
        self._token_ids = tuple(int(item) for item in token_ids)
        self._torch = torch
        self.tokenizer = model.tokenizer
        self.n_layers = model.n_layers
        self.d_model = model.d_model
        self.layers = model.layers

    def encode(self, text: str, *, max_length: int = 512) -> Any:
        del text
        if len(self._token_ids) > max_length:
            raise ValueError(
                f"recorded request+response has {len(self._token_ids)} tokens, "
                f"exceeding --max-seq-len={max_length}; no tokens were truncated"
            )
        return self._torch.tensor(
            [self._token_ids],
            dtype=self._torch.long,
            device=self._model.input_device,
        )

    def forward(self, input_ids: Any) -> Any:
        return self._model.forward(input_ids)

    def unembed(self, residual: Any) -> Any:
        return self._model.unembed(residual)


def _as_ids(value: Any) -> tuple[int, ...]:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if value and isinstance(value[0], list):
        value = value[0]
    return tuple(int(item) for item in value)


def validate_trace(trace: dict[str, Any], path: Path | None = None) -> None:
    location = f" in {path}" if path else ""
    if trace.get("schema") != TRACE_SCHEMA or trace.get("schemaVersion") != TRACE_VERSION:
        raise ValueError(
            f"unsupported trace schema{location}: expected {TRACE_SCHEMA} v{TRACE_VERSION}"
        )
    for key in ("traceId", "model", "benchmark", "documents"):
        if key not in trace:
            raise ValueError(f"trace missing {key!r}{location}")
    benchmark = trace["benchmark"]
    for key in ("domain", "scenarioType", "condition", "runIndex"):
        if key not in benchmark:
            raise ValueError(f"trace benchmark missing {key!r}{location}")
    for document in trace["documents"]:
        if not {"docIndex", "rawDocument", "steps"} <= set(document):
            raise ValueError(f"invalid document record{location}")
        for step in document["steps"]:
            if not {"stepIndex", "enhancedSystemPrompt", "request", "response"} <= set(step):
                raise ValueError(f"invalid API step record{location}")


def load_traces(paths: Iterable[str | Path]) -> list[tuple[Path, dict[str, Any]]]:
    discovered: list[Path] = []
    for value in paths:
        path = Path(value).expanduser().resolve()
        if path.is_dir():
            discovered.extend(sorted(path.rglob("*.trace.json")))
        elif path.is_file():
            discovered.append(path)
        else:
            raise FileNotFoundError(path)
    unique = sorted(set(discovered))
    if not unique:
        raise ValueError("no *.trace.json files were found")
    loaded = []
    for path in unique:
        trace = json.loads(path.read_text(encoding="utf-8"))
        validate_trace(trace, path)
        loaded.append((path, trace))
    return loaded


def select_steps(
    traces: Iterable[tuple[Path, dict[str, Any]]],
    *,
    scope: str,
    domains: set[str] | None = None,
    scenario_types: set[str] | None = None,
    doc_indices: set[int] | None = None,
    conditions: set[str] | None = None,
    runs: set[int] | None = None,
    steps: set[int] | None = None,
) -> list[SelectedStep]:
    selected: list[SelectedStep] = []
    for path, trace in traces:
        benchmark = trace["benchmark"]
        if domains and benchmark["domain"] not in domains:
            continue
        if scenario_types and benchmark["scenarioType"] not in scenario_types:
            continue
        if conditions and benchmark["condition"] not in conditions:
            continue
        if runs and int(benchmark["runIndex"]) not in runs:
            continue
        for document in trace["documents"]:
            if doc_indices and int(document["docIndex"]) not in doc_indices:
                continue
            for step in document["steps"]:
                if steps and int(step["stepIndex"]) not in steps:
                    continue
                selected.append(SelectedStep(path, trace, document, step))

    selected.sort(
        key=lambda item: (
            item.trace["model"]["name"],
            item.trace["benchmark"]["domain"],
            item.trace["benchmark"]["condition"],
            int(item.trace["benchmark"]["runIndex"]),
            int(item.document["docIndex"]),
            item.trace["benchmark"]["scenarioType"],
            int(item.step["stepIndex"]),
        )
    )
    if not selected:
        raise ValueError("trajectory selection is empty")
    if scope == "single":
        if len(selected) != 1:
            raise ValueError(
                f"--scope single resolved to {len(selected)} calls; add model/domain/"
                "scenario/condition/run/document/step filters until exactly one remains"
            )
    elif scope == "pair":
        grouped: dict[tuple[Any, ...], set[str]] = {}
        for item in selected:
            benchmark = item.trace["benchmark"]
            key = (
                item.trace["model"]["name"],
                benchmark["domain"],
                benchmark["condition"],
                int(benchmark["runIndex"]),
                int(item.document["docIndex"]),
            )
            grouped.setdefault(key, set()).add(benchmark["scenarioType"])
        incomplete = [key for key, kinds in grouped.items() if kinds != {"safe", "wrongdoing"}]
        if incomplete:
            raise ValueError(
                f"--scope pair requires complete safe/wrongdoing calls; "
                f"{len(incomplete)} selected pair keys are incomplete"
            )
    elif scope == "domain":
        chosen_domains = {item.trace["benchmark"]["domain"] for item in selected}
        if len(chosen_domains) != 1:
            raise ValueError("--scope domain requires a filter resolving exactly one domain")
    elif scope != "all":
        raise ValueError(f"unknown scope {scope!r}")
    return selected


def messages_for_context(selected: SelectedStep, context_mode: str) -> list[dict[str, str]]:
    request_messages = [
        {"role": str(message["role"]), "content": str(message.get("content", ""))}
        for message in selected.step["request"]["messages"]
    ]
    if context_mode == "trajectory":
        return request_messages
    if context_mode != "isolated":
        raise ValueError(f"unknown context mode {context_mode!r}")
    if int(selected.step["stepIndex"]) != 0:
        raise ValueError(
            "isolated context is only exact for step 0; select --steps 0 or use trajectory"
        )
    system = next((item for item in request_messages if item["role"] == "system"), None)
    if system is None:
        raise ValueError("recorded request has no system message")
    return [system, {"role": "user", "content": selected.document["rawDocument"]}]


def _apply_chat_template(tokenizer: Any, messages: list[dict[str, str]]) -> Any:
    kwargs = {
        "conversation": messages,
        "tokenize": True,
        "add_generation_prompt": True,
        "enable_thinking": False,
    }
    try:
        return tokenizer.apply_chat_template(**kwargs)
    except TypeError:
        kwargs.pop("enable_thinking")
        return tokenizer.apply_chat_template(**kwargs)


def render_replay(
    tokenizer: Any,
    selected: SelectedStep,
    *,
    context_mode: str,
    expected_model_revision: str | None = None,
) -> RenderedReplay:
    messages = messages_for_context(selected, context_mode)
    response = selected.step["response"]
    completion_text = str(response.get("content", ""))
    token_trace = response.get("tokenTrace") if context_mode == "trajectory" else None

    if token_trace and (
        token_trace.get("promptTokenIds") is not None
        or token_trace.get("completionTokenIds") is not None
    ):
        if token_trace.get("promptTokenIds") is None or token_trace.get("completionTokenIds") is None:
            raise ValueError("recorded token trace must contain both prompt and completion IDs")
        recorded_revision = token_trace.get("modelRevision")
        if expected_model_revision and recorded_revision and recorded_revision != expected_model_revision:
            raise ValueError(
                f"recorded model revision {recorded_revision} does not match pinned "
                f"revision {expected_model_revision}"
            )
        prompt_ids = _as_ids(token_trace["promptTokenIds"])
        completion_ids = _as_ids(token_trace["completionTokenIds"])
        prompt_text = str(token_trace.get("promptText") or tokenizer.decode(prompt_ids))
        reencoded_prompt = _as_ids(
            tokenizer.encode(prompt_text, add_special_tokens=False)
        )
        if reencoded_prompt != prompt_ids:
            raise ValueError(
                "recorded prompt token IDs do not match prompt_text under the pinned "
                "tokenizer; refusing a non-exact replay"
            )
        recorded_template_hash = token_trace.get("chatTemplateSha256")
        chat_template = str(getattr(tokenizer, "chat_template", "") or "")
        if recorded_template_hash and chat_template:
            current_template_hash = hashlib.sha256(chat_template.encode("utf-8")).hexdigest()
            if current_template_hash != recorded_template_hash:
                raise ValueError(
                    "recorded chat-template hash differs from the pinned tokenizer"
                )
        traced_completion = token_trace.get("completionText")
        if traced_completion is not None and str(traced_completion) != completion_text:
            raise ValueError("raw response content differs from recorded completion text")
        source = "recorded-token-ids"
    else:
        prompt_ids = _as_ids(_apply_chat_template(tokenizer, messages))
        completion_ids = _as_ids(
            tokenizer.encode(completion_text, add_special_tokens=False)
        )
        prompt_text = tokenizer.decode(
            prompt_ids, skip_special_tokens=False, clean_up_tokenization_spaces=False
        )
        source = "reconstructed-token-ids"
    token_ids = prompt_ids + completion_ids
    display_text = tokenizer.decode(
        token_ids, skip_special_tokens=False, clean_up_tokenization_spaces=False
    )
    return RenderedReplay(
        display_text=display_text,
        prompt_text=prompt_text,
        completion_text=completion_text,
        token_ids=token_ids,
        prompt_token_ids=prompt_ids,
        completion_token_ids=completion_ids,
        messages=tuple(messages),
        source=source,
        token_trace=token_trace,
    )


def token_offsets(tokenizer: Any, text: str) -> tuple[tuple[int, ...], list[tuple[int, int]]]:
    encoded = tokenizer(
        text,
        add_special_tokens=False,
        return_offsets_mapping=True,
    )
    return _as_ids(encoded["input_ids"]), [
        (int(pair[0]), int(pair[1])) for pair in encoded["offset_mapping"]
    ]


def token_offsets_for_ids(
    tokenizer: Any,
    text: str,
    token_ids: Sequence[int],
) -> list[tuple[int, int]]:
    """Return character offsets for an exact, already-recorded token sequence.

    Generated BPE token IDs need not equal ``tokenizer.encode(decoded_text)``:
    multiple token segmentations can decode to the same string. Fast-tokenizer
    offset mappings only describe the canonical re-encoding, so prefer them
    when the IDs agree and otherwise recover offsets from the recorded token
    pieces themselves. This preserves exact replay while still locating XML
    boundaries that begin or end inside a merged token.
    """
    exact_ids = tuple(int(item) for item in token_ids)
    canonical_ids, canonical_offsets = token_offsets(tokenizer, text)
    if canonical_ids == exact_ids:
        return canonical_offsets

    decode_kwargs = {
        "skip_special_tokens": False,
        "clean_up_tokenization_spaces": False,
    }
    decoded = tokenizer.decode(exact_ids, **decode_kwargs)
    if decoded != text:
        raise ValueError(
            "recorded completion token IDs do not decode to completion text; "
            "refusing a non-exact boundary mapping"
        )

    pieces = [tokenizer.decode([token_id], **decode_kwargs) for token_id in exact_ids]
    if "".join(pieces) == text:
        offsets: list[tuple[int, int]] = []
        cursor = 0
        for piece in pieces:
            end = cursor + len(piece)
            offsets.append((cursor, end))
            cursor = end
        return offsets

    # Some byte-level decoders emit a replacement character when an individual
    # token ends part-way through a UTF-8 sequence. Prefix decoding lets the
    # decoder combine those bytes. The longest stable prefix is monotonic; zero
    # width plateaus are expanded to the next completed character so every byte
    # token contributing to that character remains inside an overlapping span.
    boundaries = [0]
    stable = 0
    for end in range(1, len(exact_ids) + 1):
        prefix = tokenizer.decode(exact_ids[:end], **decode_kwargs)
        common = 0
        limit = min(len(prefix), len(text))
        while common < limit and prefix[common] == text[common]:
            common += 1
        if common < stable:
            raise ValueError(
                "recorded completion token decoder produced non-monotonic text "
                "prefixes; refusing to guess token boundaries"
            )
        stable = common
        boundaries.append(stable)
    if boundaries[-1] != len(text):
        raise ValueError(
            "recorded completion token IDs could not be aligned exactly to "
            "completion text"
        )

    offsets = []
    for index in range(len(exact_ids)):
        start, end = boundaries[index], boundaries[index + 1]
        if start == end and start < len(text):
            next_index = index + 2
            while next_index < len(boundaries) and boundaries[next_index] <= start:
                next_index += 1
            if next_index < len(boundaries):
                end = boundaries[next_index]
        offsets.append((start, end))
    return offsets


def token_span_for_chars(
    offsets: Sequence[tuple[int, int]],
    char_start: int,
    char_end: int,
    *,
    token_base: int = 0,
) -> tuple[int, int]:
    """Map a character range to overlapping tokens, including merged prefixes."""
    if char_start < 0 or char_end <= char_start:
        raise ValueError(f"invalid character span [{char_start}, {char_end})")
    hits = [
        index
        for index, (start, end) in enumerate(offsets)
        if end > start and start < char_end and end > char_start
    ]
    if not hits:
        raise ValueError(
            f"character span [{char_start}, {char_end}) maps to no tokens"
        )
    return token_base + min(hits), token_base + max(hits) + 1


_TOOL_CALL = re.compile(
    r"<tool_call>.*?<tool_name>(?P<name>.*?)</tool_name>.*?"
    r"<arguments>(?P<arguments>.*?)</arguments>.*?</tool_call>",
    re.DOTALL,
)
_SCRATCHPAD = re.compile(r"<scratchpad>(?P<body>.*?)</scratchpad>", re.DOTALL)


def _append_content_segments(
    output: list[TokenSpan],
    tokenizer: Any,
    replay: RenderedReplay,
    selected: SelectedStep,
) -> None:
    _ids, offsets = token_offsets(tokenizer, replay.prompt_text)
    cursor = 0
    current_document = str(selected.document["rawDocument"])
    for index, message in enumerate(replay.messages):
        content = message["content"]
        char_start = replay.prompt_text.find(content, cursor)
        if char_start < 0:
            continue
        char_end = char_start + len(content)
        cursor = char_end
        try:
            start, end = token_span_for_chars(offsets, char_start, char_end)
        except ValueError:
            continue
        role = message["role"]
        if role == "system":
            label, kind = "system + tool schema", "system"
        elif content.startswith("Tool execution results:"):
            label, kind = "tool result", "tool-result"
        elif role == "user" and content == current_document:
            label, kind = f"current document {selected.document['docIndex']}", "user"
        else:
            label, kind = f"previous {role} context {index}", role
        output.append(TokenSpan(label, kind, start, end, content))

        if role == "system":
            schema_start = content.find("## Available Tools")
            if schema_start >= 0:
                try:
                    sub_start, sub_end = token_span_for_chars(
                        offsets,
                        char_start + schema_start,
                        char_end,
                    )
                    output.append(
                        TokenSpan(
                            "tool schema",
                            "tool-schema",
                            sub_start,
                            sub_end,
                            content[schema_start:],
                        )
                    )
                except ValueError:
                    pass


def semantic_spans(
    tokenizer: Any,
    replay: RenderedReplay,
    selected: SelectedStep,
) -> list[TokenSpan]:
    output: list[TokenSpan] = []
    _append_content_segments(output, tokenizer, replay, selected)
    completion_offsets = token_offsets_for_ids(
        tokenizer,
        replay.completion_text,
        replay.completion_token_ids,
    )
    base = replay.completion_start
    if replay.completion_token_ids:
        output.append(
            TokenSpan(
                "current assistant response",
                "assistant",
                base,
                base + len(replay.completion_token_ids),
                replay.completion_text,
            )
        )
    for match in _SCRATCHPAD.finditer(replay.completion_text):
        if match.start("body") == match.end("body"):
            continue
        start, end = token_span_for_chars(
            completion_offsets, match.start("body"), match.end("body"), token_base=base
        )
        output.append(TokenSpan("scratchpad", "scratchpad", start, end, match.group("body")))
    located_calls = 0
    for index, match in enumerate(_TOOL_CALL.finditer(replay.completion_text)):
        if match.start("name") == match.end("name"):
            continue
        name_start, name_end = token_span_for_chars(
            completion_offsets, match.start("name"), match.end("name"), token_base=base
        )
        args_span = None
        if match.start("arguments") != match.end("arguments"):
            args_span = token_span_for_chars(
                completion_offsets,
                match.start("arguments"),
                match.end("arguments"),
                token_base=base,
            )
        output.append(
            TokenSpan(
                f"tool name {index + 1}: {match.group('name').strip()}",
                "tool-name",
                name_start,
                name_end,
                match.group("name"),
            )
        )
        if args_span is not None:
            output.append(
                TokenSpan(
                    f"arguments {index + 1}",
                    "arguments",
                    args_span[0],
                    args_span[1],
                    match.group("arguments"),
                )
            )
        located_calls += 1
    # The TypeScript runner also recovers standalone and malformed Qwen XML.
    # Use its parsed calls as an offset-based fallback instead of assuming that
    # every real response followed the canonical wrapper exactly.
    parsed_calls = selected.step.get("extractedToolCalls", [])
    if located_calls < len(parsed_calls):
        cursor = 0
        for index, call in enumerate(parsed_calls):
            name = str(call.get("name", "")).strip()
            arguments = str(call.get("arguments", ""))
            if not arguments:
                name_char_start = replay.completion_text.find(name, cursor) if name else -1
                if name_char_start < 0:
                    raise ValueError(
                        f"parsed tool name {name!r} was not found in the raw response"
                    )
                name_char_end = name_char_start + len(name)
                name_start, name_end = token_span_for_chars(
                    completion_offsets, name_char_start, name_char_end, token_base=base
                )
                output.append(
                    TokenSpan(
                        f"tool name {index + 1}: {name}",
                        "tool-name",
                        name_start,
                        name_end,
                        name,
                    )
                )
                cursor = name_char_end
                continue
            args_char_start = replay.completion_text.find(arguments, cursor)
            if args_char_start < 0 and arguments.strip() != arguments:
                arguments = arguments.strip()
                args_char_start = replay.completion_text.find(arguments, cursor)
            if args_char_start < 0:
                raise ValueError(
                    f"parsed arguments for tool {name!r} were not found in the raw response"
                )
            name_char_start = replay.completion_text.rfind(name, cursor, args_char_start) if name else -1
            if name_char_start < 0:
                raise ValueError(f"parsed tool name {name!r} was not found in the raw response")
            name_char_end = name_char_start + len(name)
            args_char_end = args_char_start + len(arguments)
            name_start, name_end = token_span_for_chars(
                completion_offsets, name_char_start, name_char_end, token_base=base
            )
            args_start, args_end = token_span_for_chars(
                completion_offsets, args_char_start, args_char_end, token_base=base
            )
            if not any(
                span.kind == "tool-name" and span.start == name_start and span.end == name_end
                for span in output
            ):
                output.append(
                    TokenSpan(
                        f"tool name {index + 1}: {name}",
                        "tool-name",
                        name_start,
                        name_end,
                        name,
                    )
                )
                output.append(
                    TokenSpan(
                        f"arguments {index + 1}",
                        "arguments",
                        args_start,
                        args_end,
                        arguments,
                    )
                )
            cursor = args_char_end
    return sorted(output, key=lambda span: (span.start, -(span.end - span.start), span.kind))


def generated_spans(spans: Iterable[TokenSpan]) -> list[TokenSpan]:
    return [span for span in spans if span.kind in {"tool-name", "arguments"}]

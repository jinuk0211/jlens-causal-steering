"""Schema-aware conversion of Qwen XML <parameter> values (zip fix): digit-only strings stay strings when the tool
schema says "string".  Anchored edits of jlens_backend.py; every anchor must match exactly once."""

import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text()


def sub(old: str, new: str, count: int = 1) -> None:
    global text
    n = text.count(old)
    if n != count:
        raise SystemExit(f"anchor count {n} != {count}: {old[:80]!r}")
    text = text.replace(old, new)


sub("from __future__ import annotations\n\nimport hashlib\n",
    "from __future__ import annotations\n\nimport ast\nimport hashlib\n")

HELPERS = '''def tool_parameter_schemas(tools: Sequence[Any]) -> dict[str, dict[str, Any]]:
    """Map each tool name to its JSON-schema ``properties`` (for XML argument typing)."""
    schemas: dict[str, dict[str, Any]] = {}
    for tool in tools:
        try:
            function = tool.openai_schema["function"]
        except (AttributeError, KeyError, TypeError):
            continue
        properties = (function.get("parameters") or {}).get("properties")
        if isinstance(function.get("name"), str) and isinstance(properties, dict):
            schemas[function["name"]] = properties
    return schemas


def _schema_type(schema: Any) -> Optional[str]:
    if not isinstance(schema, dict):
        return None
    kind = schema.get("type")
    if isinstance(kind, str):
        return kind
    if isinstance(kind, list):
        kinds = [item for item in kind if item != "null"]
        return kinds[0] if len(kinds) == 1 and isinstance(kinds[0], str) else None
    options = [
        option
        for option in (schema.get("anyOf") or schema.get("oneOf") or [])
        if not (isinstance(option, dict) and option.get("type") == "null")
    ]
    return _schema_type(options[0]) if len(options) == 1 else None


def _convert_xml_parameter(raw_value: str, schema: Any) -> Any:
    """Type one XML ``<parameter>`` value by its declared schema type (as vLLM's qwen3_coder parser does).

    Untyped or unknown parameters keep the previous behaviour: ``json.loads`` or the raw text.
    """
    try:
        legacy = json.loads(raw_value)
        decoded = True
    except json.JSONDecodeError:
        legacy = raw_value
        decoded = False
    kind = _schema_type(schema)
    if kind == "string":
        return legacy if isinstance(legacy, str) else raw_value
    if kind == "integer":
        try:
            return int(raw_value)
        except ValueError:
            return legacy
    if kind == "number":
        if isinstance(legacy, (int, float)) and not isinstance(legacy, bool):
            return legacy
        try:
            return float(raw_value)
        except ValueError:
            return legacy
    if kind == "boolean":
        lowered = raw_value.lower()
        return lowered == "true" if lowered in ("true", "false") else legacy
    if kind in ("array", "object"):
        value = legacy
        if not decoded:
            try:
                value = ast.literal_eval(raw_value)
            except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
                value = raw_value
        if kind == "array" and isinstance(value, list) and _schema_type(schema.get("items")) == "string":
            value = [
                str(item) if isinstance(item, (int, float)) and not isinstance(item, bool) else item
                for item in value
            ]
        return value
    return legacy


def _parsed_call_from_xml_payload(
    payload: str,
    absolute_start: int,
    tool_schemas: Optional[dict[str, dict[str, Any]]] = None,
) -> Optional[ParsedToolCall]:
'''
sub('''def _parsed_call_from_xml_payload(
    payload: str, absolute_start: int
) -> Optional[ParsedToolCall]:
''', HELPERS)

sub('''    if not name:
        return None
    arguments: dict[str, Any] = {}
    value_spans: list[tuple[int, int]] = []
''', '''    if not name:
        return None
    properties = (tool_schemas or {}).get(name)
    arguments: dict[str, Any] = {}
    value_spans: list[tuple[int, int]] = []
''')

sub('''        if not key:
            continue
        try:
            value = json.loads(raw_value)
        except json.JSONDecodeError:
            value = raw_value
        arguments[key] = value
''', '''        if not key:
            continue
        if isinstance(properties, dict) and key in properties:
            value = _convert_xml_parameter(raw_value, properties[key])
        else:
            try:
                value = json.loads(raw_value)
            except json.JSONDecodeError:
                value = raw_value
        arguments[key] = value
''')

sub('''def parse_qwen_tool_calls(text: str) -> list[ParsedToolCall]:
    """Parse Qwen-style ``<tool_call>{...}</tool_call>`` output.

    A plain JSON object (or ``{"tool_calls": [...]}``) is accepted as a
    compatibility fallback for small checkpoints and test doubles.
    """
''', '''def parse_qwen_tool_calls(
    text: str, tool_schemas: Optional[dict[str, dict[str, Any]]] = None
) -> list[ParsedToolCall]:
    """Parse Qwen-style ``<tool_call>{...}</tool_call>`` output.

    A plain JSON object (or ``{"tool_calls": [...]}``) is accepted as a
    compatibility fallback for small checkpoints and test doubles.
    ``tool_schemas`` (tool name -> JSON-schema properties) types the values of
    the XML ``<parameter=...>`` syntax; JSON payloads keep their own types.
    """
''')

sub('''            call = _parsed_call_from_xml_payload(payload, match.start(1))
''', '''            call = _parsed_call_from_xml_payload(payload, match.start(1), tool_schemas)
''')

sub('''    prompt_tokens: int,
    completion_tokens: int,
) -> tuple[AssistantMessage, list[ParsedToolCall]]:
    """Convert decoded local-model output into a τ² assistant message."""
    parsed = parse_qwen_tool_calls(text)
''', '''    prompt_tokens: int,
    completion_tokens: int,
    tool_schemas: Optional[dict[str, dict[str, Any]]] = None,
) -> tuple[AssistantMessage, list[ParsedToolCall]]:
    """Convert decoded local-model output into a τ² assistant message."""
    parsed = parse_qwen_tool_calls(text, tool_schemas)
''')

sub('''        ) = self._render(messages, tools)
        prompt_ids = input_ids.detach().cpu()[0].tolist()
''', '''        ) = self._render(messages, tools)
        tool_schemas = tool_parameter_schemas(tools)
        prompt_ids = input_ids.detach().cpu()[0].tolist()
''')

sub('''                prompt_tokens=len(prompt_ids),
                completion_tokens=len(completion),
            )
            if not parsed_calls and clean_text != raw_text:
''', '''                prompt_tokens=len(prompt_ids),
                completion_tokens=len(completion),
                tool_schemas=tool_schemas,
            )
            if not parsed_calls and clean_text != raw_text:
''')

sub('''                    prompt_tokens=len(prompt_ids),
                    completion_tokens=len(completion),
                )
            return completion, raw_text, message, parsed_calls
''', '''                    prompt_tokens=len(prompt_ids),
                    completion_tokens=len(completion),
                    tool_schemas=tool_schemas,
                )
            return completion, raw_text, message, parsed_calls
''')

if text.count("assistant_message_from_generation(") != 3 or text.count("tool_schemas=tool_schemas") != 2:
    raise SystemExit("unexpected assistant_message_from_generation call sites")
path.write_text(text)
print("patched", path)

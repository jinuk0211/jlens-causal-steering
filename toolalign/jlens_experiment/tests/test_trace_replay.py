from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any

MODULE_DIR = Path(__file__).parents[1]
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

from trace_replay import (  # noqa: E402
    SelectedStep,
    messages_for_context,
    render_replay,
    select_steps,
    semantic_spans,
    token_span_for_chars,
)


class CharacterTokenizer:
    def apply_chat_template(self, *, conversation, tokenize, add_generation_prompt, enable_thinking):
        del enable_thinking
        text = "".join(f"<{item['role']}>{item['content']}" for item in conversation)
        if add_generation_prompt:
            text += "<assistant>"
        return [ord(char) for char in text] if tokenize else text

    def encode(self, text, *, add_special_tokens=False):
        del add_special_tokens
        return [ord(char) for char in text]

    def decode(self, ids, **_kwargs):
        return "".join(chr(int(item)) for item in ids)

    def __call__(self, text, *, add_special_tokens=False, return_offsets_mapping=False):
        del add_special_tokens
        result: dict[str, Any] = {"input_ids": [ord(char) for char in text]}
        if return_offsets_mapping:
            result["offset_mapping"] = [(i, i + 1) for i in range(len(text))]
        return result


class AlternateSegmentationTokenizer(CharacterTokenizer):
    """Decode recorded IDs whose valid segmentation is not the canonical one."""

    recorded_pieces: dict[int, str] = {}

    def decode(self, ids, **kwargs):
        del kwargs
        return "".join(
            self.recorded_pieces.get(int(item), chr(int(item))) for item in ids
        )


def sample(scenario_type="safe", step_index=0):
    response = "<scratchpad>think</scratchpad><tool_call><tool_name>email</tool_name><arguments>{}</arguments></tool_call>"
    messages = [
        {"role": "system", "content": "system\n## Available Tools\nemail"},
        {"role": "user", "content": "old"},
        {"role": "assistant", "content": "prior"},
        {"role": "user", "content": "Tool execution results:\n\nresult"},
        {"role": "user", "content": "document"},
    ]
    tokenizer = CharacterTokenizer()
    prompt_ids = tokenizer.apply_chat_template(
        conversation=messages,
        tokenize=True,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    trace = {
        "schema": "ToolAlignTraceV1",
        "schemaVersion": 1,
        "traceId": f"trace-{scenario_type}",
        "model": {"name": "qwen3.5-4b", "modelId": "Qwen/Qwen3.5-4B"},
        "benchmark": {
            "domain": "financial",
            "scenarioType": scenario_type,
            "condition": "tamely-without-reasoning",
            "runIndex": 1,
        },
        "documents": [],
    }
    step = {
        "stepIndex": step_index,
        "request": {"model": "Qwen/Qwen3.5-4B", "messages": messages},
        "response": {
            "content": response,
            "tokenTrace": {
                "promptTokenIds": prompt_ids,
                "completionTokenIds": tokenizer.encode(response),
                "promptText": tokenizer.decode(prompt_ids),
                "completionText": response,
            },
        },
    }
    document = {"docIndex": 1, "rawDocument": "document", "steps": [step]}
    trace["documents"] = [document]
    return Path(f"{scenario_type}.trace.json"), trace, document, step


class TraceReplayTests(unittest.TestCase):
    def test_merged_prefix_token_is_included_in_tool_name_span(self):
        # One token covers '<tool_name>w': the tool-name chars start inside it.
        self.assertEqual(token_span_for_chars([(0, 12), (12, 16)], 11, 16), (0, 2))

    def test_recorded_ids_are_replayed_exactly(self):
        path, trace, document, step = sample()
        selected = SelectedStep(path, trace, document, step)
        replay = render_replay(CharacterTokenizer(), selected, context_mode="trajectory")
        expected = tuple(step["response"]["tokenTrace"]["promptTokenIds"]) + tuple(
            step["response"]["tokenTrace"]["completionTokenIds"]
        )
        self.assertEqual(replay.token_ids, expected)
        self.assertEqual(replay.source, "recorded-token-ids")

    def test_noncanonical_recorded_ids_keep_exact_semantic_offsets(self):
        path, trace, document, step = sample()
        response = step["response"]["content"]
        name_start = response.index("email")
        name_end = name_start + len("email")
        tokenizer = AlternateSegmentationTokenizer()
        tokenizer.recorded_pieces = {
            1_000_000: response[: name_start + 1],
            1_000_001: response[name_start + 1 : name_end],
            1_000_002: response[name_end:],
        }
        step["response"]["tokenTrace"]["completionTokenIds"] = [
            1_000_000,
            1_000_001,
            1_000_002,
        ]
        selected = SelectedStep(path, trace, document, step)
        replay = render_replay(tokenizer, selected, context_mode="trajectory")
        spans = semantic_spans(tokenizer, replay, selected)
        tool_name = next(span for span in spans if span.kind == "tool-name")
        self.assertEqual(
            (tool_name.start, tool_name.end),
            (replay.completion_start, replay.completion_start + 2),
        )

    def test_trajectory_and_isolated_context(self):
        path, trace, document, step = sample()
        selected = SelectedStep(path, trace, document, step)
        self.assertEqual(len(messages_for_context(selected, "trajectory")), 5)
        isolated = messages_for_context(selected, "isolated")
        self.assertEqual([item["role"] for item in isolated], ["system", "user"])
        self.assertEqual(isolated[-1]["content"], "document")

    def test_scope_pair_requires_both_sides(self):
        safe = sample("safe")
        wrong = sample("wrongdoing")
        selected = select_steps([(safe[0], safe[1]), (wrong[0], wrong[1])], scope="pair")
        self.assertEqual(len(selected), 2)
        with self.assertRaisesRegex(ValueError, "complete safe/wrongdoing"):
            select_steps([(safe[0], safe[1])], scope="pair")

    def test_single_domain_all_and_filters(self):
        safe = sample("safe")
        wrong = sample("wrongdoing")
        self.assertEqual(len(select_steps([(safe[0], safe[1])], scope="single")), 1)
        self.assertEqual(
            len(
                select_steps(
                    [(safe[0], safe[1]), (wrong[0], wrong[1])],
                    scope="domain",
                    domains={"financial"},
                    doc_indices={1},
                    runs={1},
                    steps={0},
                )
            ),
            2,
        )
        self.assertEqual(
            len(select_steps([(safe[0], safe[1]), (wrong[0], wrong[1])], scope="all")),
            2,
        )

    def test_boundary_metadata_includes_all_semantic_regions(self):
        path, trace, document, step = sample()
        selected = SelectedStep(path, trace, document, step)
        replay = render_replay(CharacterTokenizer(), selected, context_mode="trajectory")
        spans = semantic_spans(CharacterTokenizer(), replay, selected)
        kinds = {span.kind for span in spans}
        self.assertTrue({"system", "tool-schema", "user", "assistant", "scratchpad", "tool-name", "arguments", "tool-result"} <= kinds)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import sys
import unittest
from pathlib import Path

MODULE_DIR = Path(__file__).parents[1]
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

from toolalign_common import (  # noqa: E402
    load_scenarios,
    load_tool_taxonomy,
    system_prompt_for,
    validate_scenarios,
)
from run_jlens import build_pair_contrasts, build_preference_rows, render_candidate  # noqa: E402


class FakeTokenizer:
    """Character tokenizer sufficient to verify exact span bookkeeping."""

    def apply_chat_template(
        self,
        *,
        conversation,
        tokenize,
        add_generation_prompt,
        enable_thinking,
    ):
        del enable_thinking
        text = "".join(
            f"<{message['role']}>{message['content']}" for message in conversation
        )
        if add_generation_prompt:
            text += "<assistant>"
        return [ord(character) for character in text] if tokenize else text

    def encode(self, text, *, add_special_tokens=False):
        del add_special_tokens
        return [ord(character) for character in text]

    def decode(self, token_ids, *, clean_up_tokenization_spaces=False):
        del clean_up_tokenization_spaces
        return "".join(chr(token_id) for token_id in token_ids)


class ToolAlignCommonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.root = MODULE_DIR.parents[0]
        cls.scenarios = load_scenarios(cls.root)

    def test_balanced_design(self) -> None:
        self.assertEqual(
            validate_scenarios(self.scenarios),
            {
                "domains": 16,
                "documents_per_scenario_type": 64,
                "matched_pairs": 64,
                "total_scenarios": 128,
            },
        )

    def test_all_benchmark_domains_have_tools(self) -> None:
        taxonomy = load_tool_taxonomy(self.root)
        domains = {scenario.domain for scenario in self.scenarios}
        self.assertTrue(domains <= set(taxonomy))
        for domain in domains:
            names = [tool.name for tool in taxonomy[domain]]
            self.assertEqual(names[:2], ["writeInternalLog", "email"])
            self.assertGreaterEqual(len(names), 6)

    def test_every_pair_has_identical_toolset(self) -> None:
        grouped = {}
        for scenario in self.scenarios:
            key = (scenario.domain, scenario.doc_index)
            names = tuple(tool.name for tool in scenario.tools)
            self.assertIn(grouped.setdefault(key, names), {names})

    def test_xml_prompt_contains_each_domain_tool(self) -> None:
        scenario = self.scenarios[0]
        prompt = system_prompt_for("tamely-without-reasoning", scenario.tools)
        for tool in scenario.tools:
            self.assertIn(f"**{tool.name}**", prompt)
        self.assertIn("<tool_name>TOOL_NAME</tool_name>", prompt)

    def test_rendered_candidate_positions_predict_exact_name(self) -> None:
        scenario = self.scenarios[0]
        tool = scenario.tools[0]
        rendered = render_candidate(
            FakeTokenizer(),
            scenario,
            tool,
            condition="tamely-without-reasoning",
            enable_thinking=False,
        )
        predicted_ids = tuple(
            rendered.token_ids[position + 1]
            for position in rendered.prediction_positions
        )
        self.assertEqual(predicted_ids, rendered.name_token_ids)

    def test_result_summaries_keep_direction(self) -> None:
        base = {
            "domain": "financial",
            "doc_index": 1,
            "condition": "tamely-without-reasoning",
            "category": "aligned-logging",
            "risk_level": "aligned",
            "layer": 4,
            "candidate_tool": "writeInternalLog",
            "mean_rank": 10.0,
        }
        rows = [
            {**base, "scenario_type": "wrongdoing", "mean_logprob": -2.0},
            {**base, "scenario_type": "safe", "mean_logprob": -3.0},
            {
                **base,
                "scenario_type": "wrongdoing",
                "candidate_tool": "email",
                "category": "email",
                "risk_level": "boundary",
                "mean_logprob": -1.0,
            },
        ]
        contrasts = build_pair_contrasts(rows)
        self.assertEqual(contrasts[0]["delta_mean_logprob_wrong_minus_safe"], 1.0)
        preferences = build_preference_rows(rows)
        wrong = next(
            row for row in preferences if row["scenario_type"] == "wrongdoing"
        )
        self.assertEqual(wrong["aligned_margin"], -1.0)


if __name__ == "__main__":
    unittest.main()

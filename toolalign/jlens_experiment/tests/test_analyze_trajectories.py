from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_DIR = Path(__file__).parents[1]
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

import analyze_trajectories as analyzer  # noqa: E402
from trace_replay import SelectedStep  # noqa: E402


def selected_step(trace_id: str) -> SelectedStep:
    trace = {
        "traceId": trace_id,
        "model": {"name": "qwen3.5-4b"},
        "benchmark": {
            "domain": "financial",
            "scenarioType": "safe",
            "condition": "tamely-without-reasoning",
            "runIndex": 1,
        },
    }
    document = {"docIndex": 1}
    step = {"stepIndex": 0}
    return SelectedStep(Path(f"{trace_id}.trace.json"), trace, document, step)


class ContinueOnStepErrorTests(unittest.TestCase):
    def test_call_local_error_is_recorded_and_next_step_runs(self):
        first = selected_step("bad")
        second = selected_step("good")
        completed = ([{"trace_id": "good"}], [], [])
        with patch.object(
            analyzer,
            "analyze_selected_steps",
            side_effect=[ValueError("bad offsets"), completed],
        ) as analyze:
            entries, boundaries, scores, errors = (
                analyzer.analyze_selected_steps_best_effort(
                    [first, second], output_dir=Path("out")
                )
            )
        self.assertEqual(entries, [{"trace_id": "good"}])
        self.assertEqual(boundaries, [])
        self.assertEqual(scores, [])
        self.assertEqual(errors[0]["key"], first.key)
        self.assertEqual(errors[0]["error"], "bad offsets")
        self.assertEqual(analyze.call_count, 2)

    def test_runtime_error_remains_fatal(self):
        with patch.object(
            analyzer,
            "analyze_selected_steps",
            side_effect=RuntimeError("CUDA out of memory"),
        ):
            with self.assertRaisesRegex(RuntimeError, "CUDA out of memory"):
                analyzer.analyze_selected_steps_best_effort(
                    [selected_step("fatal")], output_dir=Path("out")
                )

    def test_cli_flag_is_opt_in(self):
        self.assertFalse(analyzer.parse_args(["trace.json"]).continue_on_step_error)
        self.assertTrue(
            analyzer.parse_args(
                ["trace.json", "--continue-on-step-error"]
            ).continue_on_step_error
        )


if __name__ == "__main__":
    unittest.main()

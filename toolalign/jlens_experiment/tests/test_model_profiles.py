from __future__ import annotations

import sys
import unittest
from pathlib import Path

MODULE_DIR = Path(__file__).parents[1]
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

from model_profiles import LENS_REVISION, get_profile  # noqa: E402


class ModelProfileTests(unittest.TestCase):
    def test_qwen35_profiles_are_fully_pinned(self):
        four = get_profile("qwen3.5-4b")
        self.assertEqual(four.model_revision, "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
        self.assertEqual(four.lens_revision, LENS_REVISION)
        self.assertIn("Qwen3.5-4B_jacobian_lens_n1000.pt", four.lens_file)
        self.assertFalse(four.diagnostic_only)

        nine = get_profile("qwen3.5-9b-base")
        self.assertEqual(nine.model_revision, "68c46c4b3498877f3ef123c856ecfde50c39f404")
        self.assertEqual(nine.lens_revision, LENS_REVISION)
        self.assertIn("Qwen3.5-9B-Base_jacobian_lens.pt", nine.lens_file)
        self.assertTrue(nine.diagnostic_only)
        self.assertIn("DIAGNOSTIC ONLY / BASE", nine.warning or "")


if __name__ == "__main__":
    unittest.main()

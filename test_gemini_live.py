"""Optional live model checks using synthetic conversations only."""
import os
import unittest

from eval_cases import EVAL_CASES
from review import analyze, gemini_configured


@unittest.skipUnless(os.getenv("HANDOFF_LIVE_TEST") == "1", "Live model checks are opt-in")
class GeminiReview(unittest.TestCase):
    def test_review_examples(self):
        self.assertTrue(gemini_configured(), "Set GEMINI_MODEL and Gemini API or Vertex credentials.")
        for name, source, handoff, expected in EVAL_CASES:
            with self.subTest(case=name):
                result = analyze(source, handoff, prior_approvals=[], allow_tools=False)
                self.assertEqual(expected, result["status"], result["reason"])


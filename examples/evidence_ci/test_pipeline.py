import unittest

from pipeline import run, SENTENCE_LIMIT


class PolicySelectionTest(unittest.TestCase):
    def test_default_budget_keeps_eligibility_condition(self):
        trace = run(SENTENCE_LIMIT)
        self.assertIn("only when the item is unused", trace["contexts"][0]["text"])


if __name__ == "__main__":
    unittest.main()

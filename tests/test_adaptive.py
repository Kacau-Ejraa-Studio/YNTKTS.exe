import unittest

from yntkts.adaptive import RiskLevel, choose_effort
from yntkts.models import Mode


class AdaptiveEffortTests(unittest.TestCase):
    def test_small_safe_change_prefers_speed(self):
        decision = choose_effort("Fix a typo", ["README.md"])
        self.assertEqual(decision.mode, Mode.SPEED)
        self.assertEqual(decision.risk, RiskLevel.LOW)

    def test_high_risk_cannot_be_downgraded_to_speed(self):
        decision = choose_effort(
            "Update authentication flow", ["src/auth/login.py"],
            requested_mode=Mode.SPEED,
        )
        self.assertEqual(decision.mode, Mode.THOROUGH)
        self.assertEqual(decision.risk, RiskLevel.HIGH)

    def test_complexity_and_polyglot_scope_raise_effort(self):
        decision = choose_effort(
            "Implement a feature", ["a.py", "b.ts", "c.go"], changed_lines=150
        )
        self.assertEqual(decision.mode, Mode.THOROUGH)

    def test_budget_tracks_selected_mode(self):
        decision = choose_effort("Fix a typo", ["README.md"])
        self.assertEqual(decision.budget.max_context_items, 4)
        thorough = choose_effort("Security hardening", ["src/core.py"])
        self.assertGreater(thorough.budget.max_files, decision.budget.max_files)

    def test_negative_line_count_is_rejected(self):
        with self.assertRaises(ValueError):
            choose_effort("task", [], changed_lines=-1)


if __name__ == "__main__":
    unittest.main()

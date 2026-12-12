import unittest

from yntkts.adapters import CommandResult
from yntkts.models import Mode
from yntkts.verification import (
    CheckLevel,
    VerificationCheck,
    VerificationRunner,
    select_checks_for_impact,
)


class FakeCommandAdapter:
    def __init__(self, returncodes=(0,)):
        self.returncodes = iter(returncodes)
        self.calls = []

    def run(self, args, *, approved=False, timeout=None):
        self.calls.append((tuple(args), approved, timeout))
        code = next(self.returncodes)
        return CommandResult(tuple(args), code, "", "", 0.01)


class VerificationTests(unittest.TestCase):
    def checks(self):
        return [
            VerificationCheck("quick", "Quick check", ("python", "-m", "unittest"),
                              level=CheckLevel.QUICK),
            VerificationCheck("standard", "Build", ("python", "-m", "compileall", "."),
                              level=CheckLevel.STANDARD),
            VerificationCheck("deep", "Full suite", ("python", "-m", "unittest", "discover"),
                              level=CheckLevel.DEEP),
        ]

    def test_speed_mode_skips_deeper_checks_explicitly(self):
        adapter = FakeCommandAdapter((0,))
        report = VerificationRunner(adapter, Mode.SPEED).run(self.checks())
        self.assertTrue(report.ok)
        self.assertFalse(report.fully_verified)
        self.assertEqual(report.passed, 1)
        self.assertEqual(report.skipped, 2)
        self.assertEqual(len(adapter.calls), 1)

    def test_balanced_mode_runs_quick_and_standard(self):
        adapter = FakeCommandAdapter((0, 0))
        report = VerificationRunner(adapter, Mode.BALANCED).run(self.checks())
        self.assertTrue(report.ok)
        self.assertEqual(report.passed, 2)
        self.assertEqual(report.skipped, 1)

    def test_required_failure_is_reported(self):
        adapter = FakeCommandAdapter((2, 0))
        report = VerificationRunner(adapter, Mode.BALANCED).run(self.checks())
        self.assertFalse(report.ok)
        self.assertEqual(report.failed, 1)
        self.assertEqual(report.passed, 1)

    def test_impact_selection_keeps_relevant_and_unscoped_checks(self):
        checks = [
            VerificationCheck("api", "API tests", ("python", "-m", "unittest"),
                              affected_paths=("tests/test_api.py",)),
            VerificationCheck("db", "DB tests", ("python", "-m", "unittest"),
                              affected_paths=("tests/test_db.py",)),
            VerificationCheck("lint", "Lint", ("ruff", "check", ".")),
        ]
        class Report:
            impacted_files = ("src/api.py", "tests/test_api.py")
            truncated = False
            unresolved_files = ()

        selected = select_checks_for_impact(checks, Report())
        self.assertEqual([item.id for item in selected], ["api", "lint"])

    def test_incomplete_impact_keeps_all_checks(self):
        checks = [
            VerificationCheck("api", "API tests", ("python", "-m", "unittest"),
                              affected_paths=("tests/test_api.py",)),
            VerificationCheck("db", "DB tests", ("python", "-m", "unittest"),
                              affected_paths=("tests/test_db.py",)),
        ]
        class Report:
            impacted_files = ("src/api.py",)
            truncated = True
            unresolved_files = ()

        self.assertEqual(select_checks_for_impact(checks, Report()), tuple(checks))

    def test_duplicate_check_ids_are_rejected(self):
        adapter = FakeCommandAdapter()
        check = VerificationCheck("same", "Check", ("python",))
        with self.assertRaises(ValueError):
            VerificationRunner(adapter).run([check, check])


if __name__ == "__main__":
    unittest.main()

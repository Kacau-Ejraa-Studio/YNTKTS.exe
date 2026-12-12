import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from yntkts.cli import main
from yntkts.providers import Completion, DispatchReport


class ProviderCliSafetyTests(unittest.TestCase):
    def test_secret_prompt_is_blocked_before_provider_dispatch(self):
        stderr = io.StringIO()
        with patch("yntkts.providers.ProviderRouter.dispatch") as dispatch:
            with redirect_stderr(stderr):
                code = main([
                    "complete", "--target", "openai=test-model",
                    "--prompt", "api_key=abcd123456789", "--confirm-cost",
                ])
        self.assertEqual(code, 2)
        dispatch.assert_not_called()
        self.assertIn("blocked by input moderation", stderr.getvalue())

    def test_provider_response_secrets_are_redacted_before_display(self):
        stdout = io.StringIO()
        report = DispatchReport(
            (Completion("openai", "test-model", "Result: password=hunter2"),),
            (),
        )
        with patch("yntkts.providers.ProviderRouter.dispatch", return_value=report):
            with redirect_stdout(stdout):
                code = main([
                    "complete", "--target", "openai=test-model",
                    "--prompt", "Summarize the design", "--confirm-cost",
                ])
        self.assertEqual(code, 0)
        self.assertIn("[response withheld: possible secret detected]", stdout.getvalue())
        self.assertNotIn("hunter2", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()

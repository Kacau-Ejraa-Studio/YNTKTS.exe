import unittest
from unittest.mock import patch

from yntkts.providers import Completion, ProviderRouter, ProviderTarget


class ProviderRouterTests(unittest.TestCase):
    def test_parallel_multi_provider_results_keep_target_order(self):
        def fake_complete(self, model, prompt, **kwargs):
            return Completion(self.spec.id, model, f"{self.spec.id}:{model}")
        with patch("yntkts.providers.dispatch.ProviderClient.complete", fake_complete):
            report = ProviderRouter(max_parallel=3).dispatch(
                (ProviderTarget("groq", "llama"), ProviderTarget("deepseek", "reasoner")),
                "review this",
            )
        self.assertEqual([result.provider for result in report.results], ["groq", "deepseek"])
        self.assertEqual(report.failures, ())

    def test_partial_provider_failure_does_not_hide_success(self):
        def fake_complete(self, model, prompt, **kwargs):
            if self.spec.id == "deepseek":
                raise RuntimeError("unavailable")
            return Completion(self.spec.id, model, "ok")
        with patch("yntkts.providers.dispatch.ProviderClient.complete", fake_complete):
            report = ProviderRouter().dispatch(
                (ProviderTarget("groq", "llama"), ProviderTarget("deepseek", "reasoner")),
                "review this",
            )
        self.assertEqual(len(report.results), 1)
        self.assertEqual(report.failures[0][0], "deepseek")

    def test_limits_parallel_targets(self):
        targets = tuple(ProviderTarget("ollama", f"model-{i}") for i in range(9))
        with self.assertRaises(ValueError):
            ProviderRouter().dispatch(targets, "hello")


if __name__ == "__main__":
    unittest.main()

import unittest

from yntkts.handoff import HandoffBuilder, HandoffMode
from yntkts.handoff_dispatch import HandoffDispatcher
from yntkts.providers import Completion, DispatchReport, ProviderTarget


class FakeRouter:
    def __init__(self, outputs=None):
        self.outputs = list(outputs or [])
        self.calls = []

    def dispatch(self, targets, prompt, *, max_tokens=2048, parallel=True, **kwargs):
        self.calls.append((targets, prompt, parallel))
        results = []
        failures = []
        for target in targets:
            content = self.outputs.pop(0) if self.outputs else f"response from {target.provider}"
            results.append(Completion(target.provider, target.model, content))
        return DispatchReport(tuple(results), tuple(failures))


def plan_for(mode):
    return HandoffBuilder().build(
        task="Implement a small API",
        acceptance_criteria=("returns 200",),
        files=("src/api.py",),
        mode=mode,
    )


class HandoffDispatchTests(unittest.TestCase):
    def test_single_dispatch_requires_one_target(self):
        router = FakeRouter(["implementation proposal"])
        dispatcher = HandoffDispatcher(router=router)
        report = dispatcher.dispatch(
            plan_for(HandoffMode.SINGLE),
            (ProviderTarget("openai", "model-a"),),
        )
        self.assertTrue(report.completed)
        self.assertEqual(report.turns[0].role, "response")
        self.assertEqual(len(router.calls), 1)

    def test_parallel_dispatches_independent_models(self):
        router = FakeRouter(["answer A", "answer B"])
        report = HandoffDispatcher(router=router).dispatch(
            plan_for(HandoffMode.PARALLEL),
            (ProviderTarget("openai", "a"), ProviderTarget("anthropic", "b")),
        )
        self.assertTrue(report.completed)
        self.assertEqual(len(report.turns), 2)
        self.assertTrue(router.calls[0][2])

    def test_review_sends_first_draft_to_second_model(self):
        router = FakeRouter(["draft proposal", "review notes"])
        report = HandoffDispatcher(router=router).dispatch(
            plan_for(HandoffMode.REVIEW),
            (ProviderTarget("openai", "a"), ProviderTarget("anthropic", "b")),
        )
        self.assertTrue(report.completed)
        self.assertEqual([turn.role for turn in report.turns], ["proposal", "review"])
        self.assertIn("draft proposal", router.calls[1][1])
        self.assertFalse(router.calls[1][2])

    def test_debate_has_opening_counter_and_final_turn(self):
        router = FakeRouter(["opening view", "counter view", "final view"])
        report = HandoffDispatcher(router=router).dispatch(
            plan_for(HandoffMode.DEBATE),
            (ProviderTarget("openai", "a"), ProviderTarget("anthropic", "b")),
        )
        self.assertTrue(report.completed)
        self.assertEqual([turn.role for turn in report.turns],
                         ["opening-position", "counter-position", "final-position"])
        self.assertEqual(len(router.calls), 3)

    def test_consensus_synthesizes_two_independent_responses(self):
        router = FakeRouter(["independent A", "independent B", "synthesis"])
        report = HandoffDispatcher(router=router).dispatch(
            plan_for(HandoffMode.CONSENSUS),
            (ProviderTarget("openai", "a"), ProviderTarget("anthropic", "b"),
             ProviderTarget("google", "c")),
        )
        self.assertTrue(report.completed)
        self.assertEqual(report.turns[-1].role, "consensus-synthesis")
        self.assertIn("independent A", router.calls[-1][1])
        self.assertIn("independent B", router.calls[-1][1])

    def test_secret_bearing_response_is_withheld_and_not_forwarded(self):
        router = FakeRouter(["password=hunter2", "must not be called"])
        report = HandoffDispatcher(router=router).dispatch(
            plan_for(HandoffMode.REVIEW),
            (ProviderTarget("openai", "a"), ProviderTarget("anthropic", "b")),
        )
        self.assertFalse(report.completed)
        self.assertTrue(report.turns[0].withheld)
        self.assertEqual(len(router.calls), 1)
        self.assertNotIn("hunter2", report.turns[0].content)

    def test_modes_enforce_target_counts(self):
        with self.assertRaises(ValueError):
            HandoffDispatcher(router=FakeRouter()).dispatch(
                plan_for(HandoffMode.REVIEW), (ProviderTarget("openai", "a"),)
            )
        with self.assertRaises(ValueError):
            HandoffDispatcher(router=FakeRouter()).dispatch(
                plan_for(HandoffMode.CONSENSUS),
                (ProviderTarget("openai", "a"), ProviderTarget("anthropic", "b")),
            )


if __name__ == "__main__":
    unittest.main()

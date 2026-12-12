import tempfile
import unittest
from pathlib import Path

from yntkts.execution import ExecutionEngine, RetryPolicy
from yntkts.ledger import TaskLedger
from yntkts.models import Task, TaskStatus, WorkerResult
from yntkts.orchestrator import Scheduler


class ExecutionTests(unittest.TestCase):
    def make_ledger(self, directory):
        return TaskLedger(Path(directory) / "tasks.sqlite3")

    def test_retries_only_explicitly_retryable_results(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.make_ledger(directory)
            task = ledger.add("compile", metadata={"idempotent": "true"})
            attempts = {"count": 0}

            def worker(item):
                attempts["count"] += 1
                if attempts["count"] == 1:
                    return WorkerResult(item.id, False, error="temporary", retryable=True)
                return WorkerResult(item.id, True, summary="built")

            report = ExecutionEngine(
                ledger=ledger, retry_policy=RetryPolicy(max_attempts=2)
            ).run([task], worker)

            self.assertTrue(report.ok)
            self.assertEqual(report.succeeded, 1)
            self.assertEqual(report.results[0].attempts, 2)
            self.assertEqual(attempts["count"], 2)
            self.assertEqual(ledger.list()[0].status, TaskStatus.DONE)
            self.assertIn("retry_scheduled", [event["event"] for event in ledger.events(task.id)])


    def test_non_idempotent_task_does_not_retry_by_default(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.make_ledger(directory)
            task = ledger.add("send notification")
            attempts = {"count": 0}

            def worker(item):
                attempts["count"] += 1
                return WorkerResult(item.id, False, error="uncertain result", retryable=True)

            report = ExecutionEngine(
                ledger=ledger, retry_policy=RetryPolicy(max_attempts=3)
            ).run([task], worker)

            self.assertEqual(report.results[0].attempts, 1)
            self.assertEqual(attempts["count"], 1)
            self.assertIn(
                "retry_suppressed",
                [event["event"] for event in ledger.events(task.id)],
            )

    def test_retry_can_be_explicitly_configured_without_idempotency_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.make_ledger(directory)
            task = ledger.add("controlled retry")
            attempts = {"count": 0}

            def worker(item):
                attempts["count"] += 1
                if attempts["count"] == 1:
                    return WorkerResult(item.id, False, retryable=True)
                return WorkerResult(item.id, True)

            report = ExecutionEngine(
                ledger=ledger,
                retry_policy=RetryPolicy(max_attempts=2, require_idempotent=False),
            ).run([task], worker)
            self.assertTrue(report.ok)
            self.assertEqual(report.results[0].attempts, 2)

    def test_failed_dependency_blocks_dependent_task(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.make_ledger(directory)
            first = ledger.add("first")
            second = ledger.add("second", dependencies=(first.id,))
            report = ExecutionEngine(ledger=ledger).run(
                [first, second],
                lambda item: WorkerResult(item.id, False, error="failed"),
            )

            self.assertEqual(report.failed, 1)
            self.assertEqual(report.blocked, 1)
            statuses = {task.id: task.status for task in ledger.list()}
            self.assertEqual(statuses[first.id], TaskStatus.FAILED)
            self.assertEqual(statuses[second.id], TaskStatus.BLOCKED)

    def test_interrupted_task_requires_explicit_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.make_ledger(directory)
            task = ledger.add("resume me")
            ledger.set_status(task.id, TaskStatus.RUNNING)
            engine = ExecutionEngine(ledger=ledger)

            with self.assertRaises(RuntimeError):
                engine.run([task], lambda item: WorkerResult(item.id, True))

            self.assertEqual(ledger.recover_interrupted(), [task.id])
            report = engine.run([task], lambda item: WorkerResult(item.id, True))
            self.assertTrue(report.ok)
            self.assertEqual(ledger.list()[0].status, TaskStatus.DONE)

    def test_completed_checkpoint_is_not_reexecuted(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.make_ledger(directory)
            task = ledger.add("already done")
            ledger.set_status(task.id, TaskStatus.DONE)
            calls = []
            report = ExecutionEngine(ledger=ledger).run(
                [task], lambda item: calls.append(item.id) or WorkerResult(item.id, True)
            )
            self.assertEqual(calls, [])
            self.assertEqual(report.completed_before_run, (task.id,))


if __name__ == "__main__":
    unittest.main()

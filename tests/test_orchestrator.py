import unittest
from yntkts.models import Task, WorkerResult
from yntkts.orchestrator import Scheduler

class SchedulerTests(unittest.TestCase):
    def test_dependencies_run_in_order(self):
        tasks=[Task('a','A'),Task('b','B',dependencies=('a',))]
        seen=[]
        def worker(task):
            seen.append(task.id)
            return WorkerResult(task.id, True)
        self.assertTrue(all(r.success for r in Scheduler().run(tasks,worker)))
        self.assertLess(seen.index('a'),seen.index('b'))
    def test_cycle_is_blocked(self):
        tasks=[Task('a','A',dependencies=('b',)),Task('b','B',dependencies=('a',))]
        self.assertTrue(all(not r.success for r in Scheduler().run(tasks,lambda t:WorkerResult(t.id,True))))

if __name__ == '__main__': unittest.main()

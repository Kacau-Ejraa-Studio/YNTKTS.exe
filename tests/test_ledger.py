import tempfile
import unittest
from pathlib import Path
from yntkts.ledger import TaskLedger
from yntkts.models import TaskStatus

class LedgerTests(unittest.TestCase):
    def test_add_list_and_status(self):
        with tempfile.TemporaryDirectory() as d:
            ledger=TaskLedger(Path(d)/'tasks.sqlite3')
            task=ledger.add('first')
            self.assertEqual(ledger.list()[0].id, task.id)
            ledger.set_status(task.id, TaskStatus.DONE)
            self.assertEqual(ledger.list()[0].status, TaskStatus.DONE)
    def test_unknown_dependency(self):
        with tempfile.TemporaryDirectory() as d:
            ledger=TaskLedger(Path(d)/'tasks.sqlite3')
            with self.assertRaises(ValueError): ledger.add('bad', dependencies=('missing',))

if __name__ == '__main__': unittest.main()

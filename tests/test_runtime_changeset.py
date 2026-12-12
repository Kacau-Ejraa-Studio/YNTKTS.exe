import tempfile
import unittest
from pathlib import Path

from yntkts.runtime import YNTKTSAgent


class RuntimeChangeSetTests(unittest.TestCase):
    def test_agent_factory_scopes_applier_to_project_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            agent = YNTKTSAgent.open(root)
            applier = agent.change_applier()
            self.assertEqual(applier.root, root)

    def test_agent_factory_accepts_explicit_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            agent = YNTKTSAgent.open(directory)
            applier = agent.change_applier(max_files=2, max_file_bytes=1024, max_total_bytes=2048)
            self.assertEqual(applier.max_files, 2)
            self.assertEqual(applier.max_file_bytes, 1024)
            self.assertEqual(applier.max_total_bytes, 2048)


if __name__ == "__main__":
    unittest.main()

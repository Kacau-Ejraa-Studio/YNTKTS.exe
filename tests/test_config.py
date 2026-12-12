import tempfile
import unittest
from pathlib import Path

from yntkts.config import load_config
from yntkts.models import Mode


class ConfigTests(unittest.TestCase):
    def test_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            config = load_config(Path(directory) / "missing.toml")
            self.assertEqual(config.mode, Mode.BALANCED)
            self.assertEqual(config.max_workers, 3)

    def test_invalid_worker_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text('[yntkts]\nmax_workers = 99\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(path)


if __name__ == "__main__":
    unittest.main()

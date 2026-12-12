import tempfile
import unittest
from pathlib import Path

from yntkts.memory import MemoryKind, MemoryStore


class MemoryStoreTests(unittest.TestCase):
    def make_store(self, directory):
        return MemoryStore(Path(directory) / "memory.sqlite3")

    def test_remember_retrieve_and_update_without_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            store = self.make_store(directory)
            first = store.remember(
                MemoryKind.CONVENTION, "formatting", "Use four spaces.",
                tags=("python", "style"), source="AGENTS.md",
            )
            second = store.remember(
                MemoryKind.CONVENTION, "formatting", "Use project formatter.",
                tags=("python",), source="pyproject.toml",
            )
            self.assertEqual(first.id, second.id)
            self.assertEqual(len(store.list()), 1)
            self.assertEqual(store.get(MemoryKind.CONVENTION, "formatting").value,
                             "Use project formatter.")
            self.assertEqual(store.get(MemoryKind.CONVENTION, "formatting").tags,
                             ("python",))

    def test_search_is_scoped_and_literal(self):
        with tempfile.TemporaryDirectory() as directory:
            store = self.make_store(directory)
            store.remember(MemoryKind.DECISION, "api", "Use REST API", scope="repo-a")
            store.remember(MemoryKind.DECISION, "api", "Use GraphQL", scope="repo-b")
            store.remember(MemoryKind.NOTE, "wildcard", "100% coverage", scope="repo-a")
            self.assertEqual([m.value for m in store.search("REST", scope="repo-a")],
                             ["Use REST API"])
            self.assertEqual([m.value for m in store.search("%", scope="repo-a")],
                             ["100% coverage"])

    def test_secret_like_values_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store = self.make_store(directory)
            with self.assertRaises(ValueError):
                store.remember(MemoryKind.NOTE, "credential", "api_key=example123")

    def test_secret_like_tags_and_sources_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store = self.make_store(directory)
            with self.assertRaises(ValueError):
                store.remember(
                    MemoryKind.NOTE, "tag-secret", "safe text",
                    tags=("api_key=example123",),
                )
            with self.assertRaises(ValueError):
                store.remember(
                    MemoryKind.NOTE, "source-secret", "safe text",
                    source="password=example123",
                )

    def test_forget_only_removes_target_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            store = self.make_store(directory)
            store.remember(MemoryKind.NOTE, "fact", "one", scope="a")
            store.remember(MemoryKind.NOTE, "fact", "two", scope="b")
            self.assertTrue(store.forget(MemoryKind.NOTE, "fact", scope="a"))
            self.assertFalse(store.forget(MemoryKind.NOTE, "missing", scope="a"))
            self.assertIsNone(store.get(MemoryKind.NOTE, "fact", scope="a"))
            self.assertEqual(store.get(MemoryKind.NOTE, "fact", scope="b").value, "two")

    def test_limit_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            store = self.make_store(directory)
            with self.assertRaises(ValueError):
                store.list(limit=0)


if __name__ == "__main__":
    unittest.main()

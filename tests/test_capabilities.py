import unittest

from yntkts.capabilities import (
    Capability,
    CapabilityRegistry,
    CapabilityUnavailable,
)


class CapabilityRegistryTests(unittest.TestCase):
    def test_missing_capability_is_explicit(self):
        registry = CapabilityRegistry()
        self.assertFalse(registry.supports(Capability.SUBAGENTS))
        with self.assertRaises(CapabilityUnavailable):
            registry.require(Capability.SUBAGENTS)

    def test_register_and_resolve_provider(self):
        registry = CapabilityRegistry()
        adapter = object()
        registry.register(Capability.TERMINAL, adapter)
        self.assertIs(registry.require(Capability.TERMINAL), adapter)
        self.assertEqual(registry.available(), (Capability.TERMINAL,))

    def test_duplicate_registration_requires_explicit_replace(self):
        registry = CapabilityRegistry()
        first, second = object(), object()
        registry.register(Capability.GIT, first)
        with self.assertRaises(ValueError):
            registry.register(Capability.GIT, second)
        registry.register(Capability.GIT, second, replace=True)
        self.assertIs(registry.require(Capability.GIT), second)


if __name__ == "__main__":
    unittest.main()

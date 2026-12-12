import unittest
from yntkts.models import Risk
from yntkts.safety import assess_command, redact_secrets

class SafetyTests(unittest.TestCase):
    def test_destructive_command_is_critical(self):
        self.assertEqual(assess_command('git reset --hard').risk,Risk.CRITICAL)
    def test_publish_is_high(self):
        self.assertEqual(assess_command('npm publish').risk,Risk.HIGH)
    def test_normal_command_is_low(self):
        self.assertEqual(assess_command('python -m unittest').risk,Risk.LOW)
    def test_secret_redaction(self):
        self.assertEqual(redact_secrets('api_key=abc123'),'api_key=[REDACTED]')

if __name__ == '__main__': unittest.main()

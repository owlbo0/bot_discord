import unittest
from unittest.mock import patch

from web.dashboard import create_token, verify_token


class DashboardTokenTests(unittest.TestCase):
    def test_token_round_trip(self):
        with patch.dict("os.environ", {"DASHBOARD_SECRET": "test-secret"}):
            self.assertEqual(verify_token(create_token(123)), "123")

    def test_expired_and_modified_tokens_are_rejected(self):
        with patch.dict("os.environ", {"DASHBOARD_SECRET": "test-secret"}):
            self.assertIsNone(verify_token(create_token(123, lifetime=-1)))
            valid = create_token(123)
            changed = valid[:-1] + ("a" if valid[-1] != "a" else "b")
            self.assertIsNone(verify_token(changed))

import unittest
from unittest.mock import patch

from web.dashboard import create_token, verify_token, get_dashboard_base_url, page_url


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

    def test_page_url_fallback(self):
        import web.dashboard as dash_mod
        dash_mod._cached_tunnel_url = None
        dash_mod._cached_tunnel_time = 0.0

        with patch("urllib.request.urlopen", side_effect=OSError("connection refused")):
            with patch.dict("os.environ", {"DASHBOARD_PUBLIC_URL": "https://custom.domain.com"}):
                self.assertEqual(get_dashboard_base_url(), "https://custom.domain.com")
                url = page_url(123, "calendar")
                self.assertTrue(url.startswith("https://custom.domain.com/calendar?token="))

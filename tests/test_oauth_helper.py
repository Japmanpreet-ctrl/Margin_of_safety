"""Unit tests for scripts/oauth_auth_only.py token format, CSRF state, and atomic writes."""

from datetime import datetime, timezone
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import oauth_auth_only  # noqa: E402


class TestOAuthAuthOnlyHelper(unittest.TestCase):
    def test_rejects_arguments_and_has_no_upload_calls(self) -> None:
        helper = Path(__file__).resolve().parents[1] / "scripts" / "oauth_auth_only.py"
        src = helper.read_text(encoding="utf-8")
        self.assertNotIn("videos.insert", src)
        self.assertNotIn("youtubeuploader", src)
        proc = subprocess.run([sys.executable, str(helper), "video.mp4"], capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)

    def test_serialize_oauth2_token_rfc3339_and_fields(self) -> None:
        now = datetime(2026, 12, 10, 12, 0, 0, tzinfo=timezone.utc)
        raw = {
            "access_token": "ya29.test",
            "token_type": "Bearer",
            "refresh_token": "1//test-refresh",
            "expires_in": 1800,
        }
        tok = oauth_auth_only.serialize_oauth2_token(raw, now_utc=now)
        self.assertEqual(set(tok.keys()), {"access_token", "token_type", "refresh_token", "expiry"})
        self.assertEqual(tok["expiry"], "2026-12-10T12:30:00Z")
        self.assertEqual(tok["refresh_token"], "1//test-refresh")

    def test_serialize_missing_required_fields_raises(self) -> None:
        with self.assertRaises(ValueError):
            oauth_auth_only.serialize_oauth2_token({"access_token": "x"})

    def test_callback_state_and_single_use_validation(self) -> None:
        self.assertEqual(
            oauth_auth_only.validate_callback_params({"state": ["s1"], "code": ["c1"]}, "s1", False),
            "c1",
        )
        with self.assertRaises(ValueError):
            oauth_auth_only.validate_callback_params({"code": ["c1"]}, "s1", False)
        with self.assertRaises(ValueError):
            oauth_auth_only.validate_callback_params({"state": ["wrong"], "code": ["c1"]}, "s1", False)
        with self.assertRaises(ValueError):
            oauth_auth_only.validate_callback_params({"state": ["s1"]}, "s1", False)
        with self.assertRaises(ValueError):
            oauth_auth_only.validate_callback_params({"error": ["access_denied"]}, "s1", False)
        with self.assertRaises(ValueError):
            oauth_auth_only.validate_callback_params({"state": ["s1"], "code": ["c1"]}, "s1", True)

    def test_exchange_code_failure_and_atomic_write_permissions(self) -> None:
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("fail")):
            with self.assertRaises(urllib.error.URLError):
                oauth_auth_only.exchange_code({"client_id": "a", "client_secret": "b"}, "code")

        with tempfile.TemporaryDirectory() as tmpdir:
            dest = Path(tmpdir) / "request.token"
            oauth_auth_only.write_token_atomic(dest, {"access_token": "t", "expiry": "2026-12-10T12:30:00Z"})
            self.assertTrue(dest.exists())
            mode = stat.S_IMODE(dest.stat().st_mode)
            self.assertEqual(mode, 0o600)
            self.assertEqual(json.loads(dest.read_text(encoding="utf-8"))["access_token"], "t")


if __name__ == "__main__":
    unittest.main()

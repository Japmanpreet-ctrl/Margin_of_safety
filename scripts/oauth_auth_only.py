#!/usr/bin/env python3
"""Standalone, auth-only OAuth 2.0 helper for Margin of Safety.

Performs installed/web OAuth on 127.0.0.1:8080 and atomically writes request.token
in golang.org/x/oauth2.Token JSON format (access_token, token_type, refresh_token, expiry)
with 0600 permissions. NEVER accepts a video filename and NEVER calls YouTube upload APIs.
"""

from datetime import datetime, timedelta, timezone
import hmac
import http.server
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
from typing import Dict, Optional
import urllib.parse
import urllib.request
import webbrowser

DEFAULT_SECRETS = Path.home() / ".config" / "margin-of-safety" / "client_secrets.json"
DEFAULT_TOKEN = Path.home() / ".config" / "margin-of-safety" / "request.token"
REDIRECT_URI = "http://localhost:8080/oauth2callback"
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"


def load_client_config(secrets_path: Path) -> dict:
    data = json.loads(secrets_path.read_text(encoding="utf-8"))
    cfg = data.get("web") or data.get("installed")
    if not cfg or "client_id" not in cfg or "client_secret" not in cfg:
        raise ValueError("Invalid client_secrets.json: missing web/installed client_id or client_secret")
    return cfg


def build_auth_url(client_id: str, state: str) -> str:
    params = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": REDIRECT_URI,
            "response_type": "code",
            "scope": SCOPES,
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
    )
    return f"https://accounts.google.com/o/oauth2/auth?{params}"


def serialize_oauth2_token(raw_token: Dict, now_utc: Optional[datetime] = None) -> Dict:
    """Convert Google's /token response into golang.org/x/oauth2.Token JSON format."""
    access_token = raw_token.get("access_token")
    token_type = raw_token.get("token_type")
    refresh_token = raw_token.get("refresh_token")
    expires_in = raw_token.get("expires_in")
    if not access_token or not token_type or not refresh_token or expires_in is None:
        raise ValueError("Token response missing required fields (access_token, token_type, refresh_token, expires_in)")

    base = now_utc or datetime.now(timezone.utc)
    expiry_dt = base + timedelta(seconds=int(expires_in))
    expiry_rfc3339 = expiry_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "access_token": access_token,
        "token_type": token_type,
        "refresh_token": refresh_token,
        "expiry": expiry_rfc3339,
    }


def write_token_atomic(token_path: Path, token_payload: Dict) -> None:
    """Atomically write token JSON with 0600 permissions and fsync."""
    token_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".request.token.", dir=str(token_path.parent))
    tmp_path = Path(tmp_name)
    try:
        os.chmod(tmp_path, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(token_payload, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, token_path)
        os.chmod(token_path, 0o600)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def validate_callback_params(qs: Dict, expected_state: str, already_processed: bool) -> str:
    """Validate OAuth callback query parameters and return authorization code."""
    if already_processed:
        raise ValueError("Callback already processed")
    if "error" in qs:
        raise ValueError(f"OAuth error: {qs['error'][0]}")
    state = qs.get("state", [None])[0]
    if not state or not hmac.compare_digest(state, expected_state):
        raise ValueError("Invalid or missing OAuth state")
    code = qs.get("code", [None])[0]
    if not code:
        raise ValueError("Missing authorization code")
    return code


def exchange_code(cfg: dict, code: str) -> dict:
    body = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "redirect_uri": REDIRECT_URI,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        cfg.get("token_uri", "https://oauth2.googleapis.com/token"),
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    if len(sys.argv) > 1:
        print("Error: This auth-only helper does not accept arguments or video filenames.", file=sys.stderr)
        return 1
    if not DEFAULT_SECRETS.exists():
        print(f"Error: Missing {DEFAULT_SECRETS}", file=sys.stderr)
        return 1

    cfg = load_client_config(DEFAULT_SECRETS)
    expected_state = secrets.token_urlsafe(32)
    callback_state = {"code": None, "error": None, "processed": False}

    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/oauth2callback":
                self.send_response(404)
                self.end_headers()
                return
            qs = urllib.parse.parse_qs(parsed.query)
            try:
                code = validate_callback_params(qs, expected_state, callback_state["processed"])
                callback_state["code"] = code
                callback_state["processed"] = True
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"Authorization complete. You may close this tab.")
            except ValueError as exc:
                callback_state["error"] = str(exc)
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Authorization failed.")

        def log_message(self, format: str, *args) -> None:
            pass

    server = http.server.HTTPServer(("127.0.0.1", 8080), CallbackHandler)
    try:
        url = build_auth_url(cfg["client_id"], expected_state)
        print("Opening browser for YouTube OAuth authorization on http://localhost:8080/oauth2callback ...")
        webbrowser.open(url)
        server.handle_request()
    finally:
        server.server_close()

    if callback_state["error"] or not callback_state["code"]:
        print(f"Error: {callback_state['error'] or 'Authorization code was not received.'}", file=sys.stderr)
        return 1

    try:
        raw_token = exchange_code(cfg, callback_state["code"])
        oauth2_token = serialize_oauth2_token(raw_token)
        write_token_atomic(DEFAULT_TOKEN, oauth2_token)
    except Exception as exc:
        print(f"Error: Token exchange or write failed: {type(exc).__name__}", file=sys.stderr)
        return 1

    print(f"Success: OAuth token saved to {DEFAULT_TOKEN} (mode 600). No video was uploaded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

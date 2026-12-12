"""HTTP client with timeout, retry/backoff, rate limiting, caching, and size limits."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import time
from typing import Dict, Optional
import urllib.error
import urllib.request


@dataclass
class HttpResponse:
    status_code: int
    content_type: str
    body: bytes
    url: str
    from_cache: bool = False

    def json(self) -> dict:
        return json.loads(self.body.decode("utf-8"))

    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


class HttpClientError(Exception):
    """Raised when an HTTP request fails after retries or violates limits."""


class HttpClient:
    """Safe, rate-limited HTTP client for primary-source retrieval."""

    def __init__(
        self,
        user_agent: str = "MarginOfSafetyAgent/0.1 (forensic-engineering-research)",
        timeout_sec: float = 15.0,
        max_retries: int = 2,
        min_interval_sec: float = 0.5,
        max_bytes: int = 10 * 1024 * 1024,
        cache_dir: Optional[Path] = None,
    ) -> None:
        self.user_agent = user_agent
        self.timeout_sec = timeout_sec
        self.max_retries = max_retries
        self.min_interval_sec = min_interval_sec
        self.max_bytes = max_bytes
        self.cache_dir = cache_dir
        self._last_request_ts: float = 0.0

    def _cache_path(self, url: str) -> Optional[Path]:
        if self.cache_dir is None:
            return None
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return self.cache_dir / f"{digest}.cache"

    def _rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_request_ts
        if elapsed < self.min_interval_sec:
            time.sleep(self.min_interval_sec - elapsed)
        self._last_request_ts = time.monotonic()

    def get(
        self,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        allowed_content_types: Optional[tuple] = None,
    ) -> HttpResponse:
        cache_file = self._cache_path(url)
        if cache_file and cache_file.exists():
            meta_file = cache_file.with_suffix(".meta.json")
            meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
            return HttpResponse(
                status_code=meta.get("status_code", 200),
                content_type=meta.get("content_type", "application/octet-stream"),
                body=cache_file.read_bytes(),
                url=url,
                from_cache=True,
            )

        req_headers = {"User-Agent": self.user_agent}
        if headers:
            req_headers.update(headers)

        last_err: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            self._rate_limit()
            req = urllib.request.Request(url, headers=req_headers, method="GET")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                    ctype = resp.headers.get("Content-Type", "").split(";")[0].strip().lower()
                    if allowed_content_types and ctype not in allowed_content_types:
                        raise HttpClientError(f"Disallowed content-type '{ctype}' from {url}")
                    raw = resp.read(self.max_bytes + 1)
                    if len(raw) > self.max_bytes:
                        raise HttpClientError(f"Response exceeded max_bytes ({self.max_bytes}) for {url}")
                    if cache_file:
                        cache_file.parent.mkdir(parents=True, exist_ok=True)
                        cache_file.write_bytes(raw)
                        cache_file.with_suffix(".meta.json").write_text(
                            json.dumps({"status_code": resp.status, "content_type": ctype}),
                            encoding="utf-8",
                        )
                    return HttpResponse(
                        status_code=resp.status,
                        content_type=ctype,
                        body=raw,
                        url=url,
                    )
            except (urllib.error.URLError, TimeoutError, HttpClientError) as exc:
                last_err = exc
                if attempt < self.max_retries:
                    time.sleep(0.5 * (2**attempt))
                continue

        raise HttpClientError(f"GET {url} failed after {self.max_retries + 1} attempts: {last_err}")

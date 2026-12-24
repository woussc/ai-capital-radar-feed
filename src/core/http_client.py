"""Deterministic HTTP client: retry/backoff, rate limit, conditional cache.

Stdlib only. SEC EDGAR fair-access: <= 5 req/sec here (SEC allows 10),
declared User-Agent from SEC_USER_AGENT env.
"""
from __future__ import annotations

import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

DEFAULT_UA = "ai-capital-radar-feeds (contact: set SEC_USER_AGENT env)"


@dataclass
class Response:
    status: int
    body: bytes
    headers: dict
    from_cache: bool = False


@dataclass
class HttpClient:
    max_rps: float = 5.0
    max_retries: int = 3
    backoff_base: float = 0.5
    user_agent: str = field(
        default_factory=lambda: os.environ.get("SEC_USER_AGENT", DEFAULT_UA))
    _last_request_at: float = 0.0
    _cache: dict = field(default_factory=dict)  # url -> (etag, last_modified, body)
    telemetry: dict = field(default_factory=lambda: {"non_200": 0, "requests": 0,
                                                     "cache_hits": 0, "retries": 0,
                                                     "http_429_count": 0})

    def _throttle(self) -> None:
        if self.max_rps <= 0:
            return
        wait = (1.0 / self.max_rps) - (time.monotonic() - self._last_request_at)
        if wait > 0:
            time.sleep(wait)
        self._last_request_at = time.monotonic()

    def get(self, url: str, opener=None) -> Response:
        """GET with ETag/If-Modified-Since caching and exponential backoff.

        `opener(request) -> (status, headers, body)` is injectable for tests.
        """
        headers = {"User-Agent": self.user_agent, "Accept-Encoding": "identity"}
        cached = self._cache.get(url)
        if cached:
            etag, last_modified, _ = cached
            if etag:
                headers["If-None-Match"] = etag
            if last_modified:
                headers["If-Modified-Since"] = last_modified

        last_exc = None
        for attempt in range(self.max_retries + 1):
            self._throttle()
            self.telemetry["requests"] += 1
            try:
                if opener is not None:
                    status, resp_headers, body = opener(url, headers)
                else:
                    req = urllib.request.Request(url, headers=headers)
                    try:
                        with urllib.request.urlopen(req, timeout=30) as r:
                            status, resp_headers, body = r.status, dict(r.headers), r.read()
                    except urllib.error.HTTPError as e:
                        status, resp_headers, body = e.code, dict(e.headers or {}), e.read()
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_exc = exc
                status, resp_headers, body = None, {}, b""

            if status == 304 and cached:
                self.telemetry["cache_hits"] += 1
                return Response(200, cached[2], resp_headers, from_cache=True)
            if status == 200:
                self._cache[url] = (resp_headers.get("ETag"),
                                    resp_headers.get("Last-Modified"), body)
                return Response(200, body, resp_headers)
            if status is not None:
                self.telemetry["non_200"] += 1
                if status == 429:
                    self.telemetry["http_429_count"] += 1
                if status < 500 and status != 429:
                    return Response(status, body, resp_headers)
            if attempt < self.max_retries:
                self.telemetry["retries"] += 1
                time.sleep(self.backoff_base * (2 ** attempt))
        if last_exc is not None:
            raise last_exc
        return Response(status or 0, body, resp_headers)

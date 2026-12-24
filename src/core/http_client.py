"""Deterministic HTTP client: retry/backoff, rate limit, conditional cache.

Stdlib only. SEC EDGAR fair-access: <= 5 req/sec here (SEC allows 10),
declared User-Agent from SEC_USER_AGENT env.
"""
from __future__ import annotations

import gzip
import http.client
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

# Declared-format default. SEC EDGAR fair access requires an email-shaped
# contact in the User-Agent and returns HTTP 403 without one (verified
# 2026-12-24: repo-URL form is rejected). Set SEC_USER_AGENT env to
# "<project name> <contact email>" for live EDGAR fetches (Phase 4 Actions
# variable/secret); no contact address is committed to this public repo.
DEFAULT_UA = "ai-capital-radar-feed (https://github.com/woussc/ai-capital-radar-feed)"



def _maybe_gunzip(headers: dict, body: bytes) -> bytes:
    """FERC eLibrary truncates identity-encoded bodies through some
    proxies (verified 2026-12-24); gzip responses arrive intact."""
    encoding = ""
    for key, value in (headers or {}).items():
        if key.lower() == "content-encoding":
            encoding = str(value).lower()
    if body[:2] == b"\x1f\x8b" and ("gzip" in encoding or not encoding):
        return gzip.decompress(body)
    return body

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
    timeout: float = 30.0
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
        headers = {"User-Agent": self.user_agent, "Accept-Encoding": "gzip"}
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
                        with urllib.request.urlopen(req, timeout=self.timeout) as r:
                            status, resp_headers, body = r.status, dict(r.headers), r.read()
                    except urllib.error.HTTPError as e:
                        status, resp_headers, body = e.code, dict(e.headers or {}), e.read()
            except (urllib.error.URLError, TimeoutError, OSError,
                    http.client.HTTPException) as exc:
                last_exc = exc
                status, resp_headers, body = None, {}, b""

            if status == 304 and cached:
                self.telemetry["cache_hits"] += 1
                return Response(200, cached[2], resp_headers, from_cache=True)
            if status == 200:
                body = _maybe_gunzip(resp_headers, body)
                # Cache the decompressed body: a 304 returns it verbatim,
                # and caching raw gzip broke the second fetch of the same
                # URL in one run (company_tickers, Phase 4 pre-baseline).
                self._cache[url] = (resp_headers.get("ETag"),
                                    resp_headers.get("Last-Modified"), body)
                return Response(200, body, resp_headers)
            if status is not None:
                self.telemetry["non_200"] += 1
                if status == 429:
                    self.telemetry["http_429_count"] += 1
                if status < 500 and status != 429:
                    return Response(status, _maybe_gunzip(resp_headers, body),
                                resp_headers)
            if attempt < self.max_retries:
                self.telemetry["retries"] += 1
                time.sleep(self.backoff_base * (2 ** attempt))
        if last_exc is not None:
            raise last_exc
        return Response(status or 0, body, resp_headers)


    def post(self, url: str, data: bytes = b"",
             content_type: str | None = None, opener=None) -> Response:
        """POST with the same retry/backoff/telemetry as get().

        Needed for FERC eLibrary AdvancedSearch (JSON body) and the PJM
        cycle queue XML export (empty-body POST generates the file).
        `opener(url, headers, data) -> (status, headers, body)` injectable.
        """
        headers = {"User-Agent": self.user_agent,
                   "Accept-Encoding": "gzip"}
        if content_type:
            headers["Content-Type"] = content_type
        last_exc = None
        status, resp_headers, body = None, {}, b""
        for attempt in range(self.max_retries + 1):
            self._throttle()
            self.telemetry["requests"] += 1
            try:
                if opener is not None:
                    status, resp_headers, body = opener(url, headers, data)
                else:
                    req = urllib.request.Request(url, data=data,
                                                 headers=headers,
                                                 method="POST")
                    try:
                        with urllib.request.urlopen(
                                req, timeout=self.timeout) as r:
                            status = r.status
                            resp_headers, body = dict(r.headers), r.read()
                    except urllib.error.HTTPError as e:
                        status = e.code
                        resp_headers = dict(e.headers or {})
                        body = e.read()
            except (urllib.error.URLError, TimeoutError, OSError,
                    http.client.HTTPException) as exc:
                last_exc = exc
                status, resp_headers, body = None, {}, b""
            if status == 200:
                return Response(200, _maybe_gunzip(resp_headers, body),
                                resp_headers)
            if status is not None:
                self.telemetry["non_200"] += 1
                if status == 429:
                    self.telemetry["http_429_count"] += 1
                if status < 500 and status != 429:
                    return Response(status, _maybe_gunzip(resp_headers, body),
                                resp_headers)
            if attempt < self.max_retries:
                self.telemetry["retries"] += 1
                time.sleep(self.backoff_base * (2 ** attempt))
        if last_exc is not None:
            raise last_exc
        return Response(status or 0, body, resp_headers)

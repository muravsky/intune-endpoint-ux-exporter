"""Microsoft Graph HTTP client with pagination, retries, and throttling."""

from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.auth import AuthProvider

logger = logging.getLogger(__name__)


class GraphError(Exception):
    def __init__(self, message: str, *, status: int | None = None, url: str | None = None):
        super().__init__(message)
        self.status = status
        self.url = url


@dataclass
class GraphClientStats:
    requests_total: int = 0
    errors_total: int = 0
    throttles_total: int = 0
    request_duration_seconds: float = 0.0

    def reset_window(self) -> None:
        self.request_duration_seconds = 0.0


@dataclass
class GraphClient:
    auth: AuthProvider
    timeout: float
    max_retries: int
    stats: GraphClientStats = field(default_factory=GraphClientStats)

    def get_paginated(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        next_url: str | None = url
        first = True
        while next_url:
            data = self._request(
                "GET",
                next_url,
                params=params if first else None,
            )
            first = False
            batch = data.get("value")
            if isinstance(batch, list):
                items.extend(batch)
            next_url = data.get("@odata.nextLink")
        return items

    def get_json(
        self,
        path: str,
        *,
        base_url: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = path if path.startswith("http") else f"{base_url.rstrip('/')}/{path.lstrip('/')}"
        return self._request("GET", url, params=params)

    def get_all(
        self,
        path: str,
        *,
        base_url: str,
        params: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"
        return self.get_paginated(url, params=params)

    def _request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        attempt = 0
        while True:
            attempt += 1
            token = self.auth.get_access_token()
            headers = {
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            }
            start = time.perf_counter()
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    response = client.request(method, url, headers=headers, params=params)
            except httpx.RequestError as exc:
                self.stats.requests_total += 1
                self.stats.errors_total += 1
                if attempt > self.max_retries:
                    raise GraphError(str(exc), url=url) from exc
                self._backoff(attempt)
                continue
            finally:
                elapsed = time.perf_counter() - start
                self.stats.request_duration_seconds += elapsed

            self.stats.requests_total += 1

            if response.status_code == 429:
                self.stats.throttles_total += 1
                if attempt > self.max_retries:
                    self.stats.errors_total += 1
                    raise GraphError(
                        "Graph throttling limit exceeded",
                        status=429,
                        url=url,
                    )
                retry_after = response.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    time.sleep(int(retry_after))
                else:
                    self._backoff(attempt)
                continue

            if response.status_code == 401 and attempt <= self.max_retries:
                logger.warning(
                    "Graph returned 401; refreshing token",
                    extra={"structured": {"url": url, "attempt": attempt}},
                )
                continue

            if response.status_code >= 500 and attempt <= self.max_retries:
                self._backoff(attempt)
                continue

            if response.status_code >= 400:
                self.stats.errors_total += 1
                logger.error(
                    "Graph request failed",
                    extra={
                        "structured": {
                            "url": url,
                            "status": response.status_code,
                            "body_preview": response.text[:200],
                        }
                    },
                )
                raise GraphError(
                    f"Graph HTTP {response.status_code}",
                    status=response.status_code,
                    url=url,
                )

            if not response.content:
                return {}

            data = response.json()
            if not isinstance(data, dict):
                raise GraphError("Unexpected Graph response type", url=url)
            return data

    @staticmethod
    def _backoff(attempt: int) -> None:
        delay = min(60.0, (2 ** attempt) + random.uniform(0, 1))
        time.sleep(delay)
"""Simple in-memory sliding-window per-IP rate limiter for Gemini endpoints."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request


class IPRateLimiter:
    def __init__(self, max_requests: int = 30, window_seconds: int = 300) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    @staticmethod
    def client_ip(request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
        if request.client and request.client.host:
            return request.client.host
        return "unknown"

    def check(self, request: Request) -> None:
        ip = self.client_ip(request)
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[ip]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                raise HTTPException(
                    status_code=429,
                    detail="बहुत अधिक अनुरोध (Rate limit exceeded). कृपया कुछ मिनट बाद पुनः प्रयास करें।",
                )
            q.append(now)

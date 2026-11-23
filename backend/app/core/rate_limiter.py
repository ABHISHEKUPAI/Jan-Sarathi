"""Rate limiting and abuse prevention middleware and dependencies."""

import time
from collections import defaultdict, deque
from threading import Lock
from typing import NamedTuple

import jwt
from fastapi import HTTPException, Request, status

from app.core.config import settings


class RateLimitResult(NamedTuple):
    allowed: bool
    retry_after: int


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding window rate limiter."""

    def __init__(self):
        self._history: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(
        self,
        identifier: str,
        max_requests: int,
        window_seconds: int,
    ) -> RateLimitResult:
        """Check if request from identifier is allowed under sliding window."""
        now = time.time()
        cutoff = now - window_seconds

        with self._lock:
            queue = self._history[identifier]

            # Purge timestamps outside the active window
            while queue and queue[0] < cutoff:
                queue.popleft()

            if len(queue) >= max_requests:
                # Calculate remaining seconds until oldest request expires
                oldest = queue[0]
                retry_after = max(1, int(oldest + window_seconds - now))
                return RateLimitResult(allowed=False, retry_after=retry_after)

            queue.append(now)
            return RateLimitResult(allowed=True, retry_after=0)

    def reset(self, identifier: str | None = None):
        """Reset history for a specific identifier or all."""
        with self._lock:
            if identifier:
                self._history.pop(identifier, None)
            else:
                self._history.clear()


# Global limiter instance
global_limiter = SlidingWindowRateLimiter()


class RateLimitDependency:
    """FastAPI route dependency enforcing rate limits on endpoints."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds

    async def __call__(self, request: Request):
        # Determine client key: User ID if authenticated, else IP address
        client_key = request.client.host if request.client else "unknown_ip"
        auth_header = request.headers.get("Authorization")

        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
            try:
                payload = jwt.decode(
                    token,
                    settings.secret_key,
                    algorithms=[settings.algorithm],
                    options={"verify_exp": False},
                )
                sub = payload.get("sub")
                if sub:
                    client_key = f"user:{sub}"
            except Exception:
                pass

        result = global_limiter.check(
            identifier=client_key,
            max_requests=self.max_requests,
            window_seconds=self.window_seconds,
        )

        if not result.allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="अनुरोध दर सीमा पार हो गई है। कृपया थोड़ी देर बाद पुनः प्रयास करें। (Rate limit exceeded. Please try again shortly.)",
                headers={"Retry-After": str(result.retry_after)},
            )


# Common rate limit profiles
standard_limiter = RateLimitDependency(max_requests=60, window_seconds=60)
heavy_media_limiter = RateLimitDependency(max_requests=15, window_seconds=60)
submission_limiter = RateLimitDependency(max_requests=10, window_seconds=60)

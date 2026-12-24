import hmac
import json
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Header, HTTPException, Request, status

from .config import get_settings


@dataclass
class AuditEvent:
    action: str
    actor: str
    approved: bool


class InMemoryRateLimiter:
    def __init__(self, limit: int = 60, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> bool:
        now = time.monotonic()
        bucket = self._requests[key]
        while bucket and now - bucket[0] > self.window_seconds:
            bucket.popleft()
        if len(bucket) >= self.limit:
            return False
        bucket.append(now)
        return True


rate_limiter = InMemoryRateLimiter()


def client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded and get_settings().trust_proxy:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def enforce_rate_limit(request: Request) -> None:
    if not rate_limiter.check(client_key(request)):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit exceeded")


@dataclass(frozen=True)
class Principal:
    actor: str
    organisation: str | None = None  # None means single-organisation mode

    def check_organisation(self, organisation: str) -> None:
        if self.organisation is not None and organisation != self.organisation:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Not permitted for this organisation"
            )

    def __str__(self) -> str:
        return self.actor


def _matches(supplied: str, expected: str) -> bool:
    return hmac.compare_digest(supplied.encode(), expected.encode())


def _tenant_keys(raw: str) -> dict[str, str]:
    try:
        keys = json.loads(raw)
    except json.JSONDecodeError:
        keys = None
    if not isinstance(keys, dict) or not keys or not all(
        key and isinstance(value, str) and value for key, value in keys.items()
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API authentication is misconfigured",
        )
    return keys


def require_api_key(x_api_key: str | None = Header(default=None)) -> Principal:
    settings = get_settings()
    if settings.tenant_keys_json:
        for key, organisation in _tenant_keys(settings.tenant_keys_json).items():
            if x_api_key and _matches(x_api_key, key):
                return Principal(actor=f"tenant:{organisation}", organisation=organisation)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
    if settings.env == "development" and settings.secret_key is None:
        return Principal(actor="development-user")
    if settings.secret_key is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API authentication is not configured",
        )
    if not x_api_key or not _matches(x_api_key, settings.secret_key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
    return Principal(actor="api-user")


def require_human_approval(x_human_approval: str | None = Header(default=None)) -> None:
    if x_human_approval != "approved":
        raise HTTPException(
            status_code=status.HTTP_428_PRECONDITION_REQUIRED,
            detail="Human approval required for risky write actions",
        )


def approved_action(action_name: str) -> Callable[[str | None], None]:
    def dependency(x_human_approval: str | None = Header(default=None)) -> None:
        require_human_approval(x_human_approval)

    return dependency

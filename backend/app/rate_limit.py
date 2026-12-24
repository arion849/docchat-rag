"""Per-IP rate limiting (slowapi) shared by routers and the app factory."""

from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings


def client_ip(request: Request) -> str:
    """Identify the visitor for rate limiting.

    X-Forwarded-For can be sent by the client, so behind a proxy we read the
    header the proxy itself sets (X-Real-IP on Railway). Only configure
    CLIENT_IP_HEADER when such a proxy is in front of the app.
    """
    if settings.client_ip_header:
        ip = request.headers.get(settings.client_ip_header)
        if ip:
            return ip.strip()
    return get_remote_address(request)


limiter = Limiter(key_func=client_ip, enabled=settings.rate_limit_enabled)


def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """Report 429s in the same {"detail": ...} shape as every other error."""
    return JSONResponse(
        status_code=429,
        content={
            "detail": "You're going a little fast for the demo. "
            f"The limit is {exc.detail}. Please wait a moment and try again."
        },
    )

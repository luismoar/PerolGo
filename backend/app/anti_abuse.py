"""Lightweight in-memory anti-abuse guards for public API endpoints."""

import os
import threading
import time
from collections import deque

from fastapi import HTTPException, Request, status

ALLOWED_ORIGIN_PREFIXES = (
    "https://perolgo.com",
    "https://www.perolgo.com",
    "https://perolgo.cloud.run",
    "https://perolgo-564284384020.europe-west1.run.app",
    "https://perolgo-agbp2nkx3a-ew.a.run.app",
    "https://perolgo-564284384020.europe-west2.run.app",
    "https://perolgo-agbp2nkx3a-nw.a.run.app",
    "http://localhost:",
    "http://127.0.0.1:",
)

MAX_PARTICIPANTS_PER_EVENT = 50
MAX_ITEMS_PER_EVENT = 300
MAX_PAYMENTS_PER_EVENT = 300

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

_BLOCKED_SPA_EXTENSIONS = (
    ".env",
    ".php",
    ".ini",
    ".yml",
    ".yaml",
    ".toml",
    ".xml",
    ".sql",
    ".bak",
    ".config",
    ".conf",
    ".sh",
    ".log",
    ".zip",
    ".tar",
    ".gz",
    ".asp",
    ".aspx",
    ".jsp",
    ".map",
    ".json",
    ".js",
    ".css",
    ".txt",
)

_BLOCKED_SPA_MARKERS = (
    "wp-admin",
    "wp-login",
    "wp-content",
    "wp-includes",
    "phpmyadmin",
    "cgi-bin",
    "xmlrpc.php",
    "actuator",
)


def is_blocked_spa_path(full_path: str) -> bool:
    """Return True for scanner/probe paths that should return 404 instead of index.html."""
    cleaned = full_path.strip().lstrip("/").lower()
    if not cleaned:
        return False
    segments = [seg for seg in cleaned.split("/") if seg]
    if any(seg.startswith(".") for seg in segments):
        return True
    if any(marker in cleaned for marker in _BLOCKED_SPA_MARKERS):
        return True
    if cleaned.endswith(_BLOCKED_SPA_EXTENSIONS):
        return True
    return False


def _int_env(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, str(default))))
    except ValueError:
        return default


def extract_client_ip(request: Request) -> str:
    """Extract client IP using the rightmost X-Forwarded-For entry added by the proxy."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        parts = [part.strip() for part in forwarded.split(",") if part.strip()]
        if parts:
            return parts[-1]
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def validate_origin(request: Request) -> None:
    """Reject cross-origin requests from untrusted browser origins."""
    origin = request.headers.get("origin", "").strip().rstrip("/")
    if origin and not any(
        origin == prefix.rstrip("/") or origin.startswith(prefix)
        for prefix in ALLOWED_ORIGIN_PREFIXES
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Origen no permitido.",
        )


def _prune(bucket: deque[float], cutoff: float) -> None:
    while bucket and bucket[0] <= cutoff:
        bucket.popleft()


class RateLimiter:
    def __init__(self, env_max: str, default_max: int, env_window: str, default_window: int) -> None:
        self._env_max = env_max
        self._default_max = default_max
        self._env_window = env_window
        self._default_window = default_window
        self._lock = threading.Lock()
        self._per_ip: dict[str, deque[float]] = {}

    def reset(self) -> None:
        with self._lock:
            self._per_ip.clear()

    def check(self, request: Request, detail: str = "Demasiadas solicitudes. Espera un momento.") -> None:
        ip_max = _int_env(self._env_max, self._default_max)
        ip_window = _int_env(self._env_window, self._default_window)
        now = time.monotonic()
        ip = extract_client_ip(request)
        cutoff = now - ip_window

        with self._lock:
            bucket = self._per_ip.get(ip)
            if bucket is None:
                bucket = deque()
                self._per_ip[ip] = bucket
            _prune(bucket, cutoff)
            if len(bucket) >= ip_max:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=detail,
                )
            bucket.append(now)

            if len(self._per_ip) > 500:
                stale_ips = [k for k, v in self._per_ip.items() if not v or v[-1] <= cutoff]
                for k in stale_ips:
                    del self._per_ip[k]


class EventCreationGuard:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._per_ip: dict[str, deque[float]] = {}
        self._global: deque[float] = deque()

    def reset(self) -> None:
        with self._lock:
            self._per_ip.clear()
            self._global.clear()

    def check(self, request: Request, honeypot_value: str) -> None:
        # 1. Honeypot: real users never fill this hidden field
        if honeypot_value.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se pudo validar la solicitud.",
            )

        # 2. Origin validation (enforced when header is present)
        validate_origin(request)

        # 3. Sliding-window per-IP and global rate limits (in memory, 0 Firestore ops)
        ip_max = _int_env("PEROLGO_RATE_IP_MAX", 5)
        ip_window = _int_env("PEROLGO_RATE_IP_WINDOW_SECONDS", 600)
        global_max = _int_env("PEROLGO_RATE_GLOBAL_MAX", 30)
        global_window = _int_env("PEROLGO_RATE_GLOBAL_WINDOW_SECONDS", 3600)

        now = time.monotonic()
        ip = extract_client_ip(request)

        with self._lock:
            _prune(self._global, now - global_window)
            if len(self._global) >= global_max:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Límite temporal de eventos alcanzado. Inténtalo más tarde.",
                )

            ip_cutoff = now - ip_window
            bucket = self._per_ip.get(ip)
            if bucket is None:
                bucket = deque()
                self._per_ip[ip] = bucket
            _prune(bucket, ip_cutoff)
            if len(bucket) >= ip_max:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Has creado demasiados eventos en poco tiempo. Espera unos minutos.",
                )

            bucket.append(now)
            self._global.append(now)

            if len(self._per_ip) > 500:
                stale_ips = [k for k, v in self._per_ip.items() if not v or v[-1] <= ip_cutoff]
                for k in stale_ips:
                    del self._per_ip[k]


event_creation_guard = EventCreationGuard()
mutation_guard = RateLimiter("PEROLGO_RATE_MUTATION_MAX", 60, "PEROLGO_RATE_MUTATION_WINDOW_SECONDS", 60)
lookup_guard = RateLimiter("PEROLGO_RATE_LOOKUP_MAX", 30, "PEROLGO_RATE_LOOKUP_WINDOW_SECONDS", 60)
code_guard = RateLimiter("PEROLGO_RATE_CODE_MAX", 20, "PEROLGO_RATE_CODE_WINDOW_SECONDS", 60)


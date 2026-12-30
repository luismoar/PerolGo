"""Lightweight in-memory anti-abuse guards for public event creation."""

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


def _int_env(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, str(default))))
    except ValueError:
        return default


class EventCreationGuard:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._per_ip: dict[str, deque[float]] = {}
        self._global: deque[float] = deque()

    def reset(self) -> None:
        with self._lock:
            self._per_ip.clear()
            self._global.clear()

    def _client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            first = forwarded.split(",", 1)[0].strip()
            if first:
                return first
        if request.client and request.client.host:
            return request.client.host
        return "unknown"

    def _prune(self, bucket: deque[float], cutoff: float) -> None:
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

    def check(self, request: Request, honeypot_value: str) -> None:
        # 1. Honeypot: real users never fill this hidden field
        if honeypot_value.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se pudo validar la solicitud.",
            )

        # 2. Origin validation (only enforced when header is present)
        origin = request.headers.get("origin", "").strip().rstrip("/")
        if origin and not any(
            origin == prefix.rstrip("/") or origin.startswith(prefix)
            for prefix in ALLOWED_ORIGIN_PREFIXES
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Origen no permitido.",
            )

        # 3. Sliding-window per-IP and global rate limits (in memory, 0 Firestore ops)
        ip_max = _int_env("PEROLGO_RATE_IP_MAX", 5)
        ip_window = _int_env("PEROLGO_RATE_IP_WINDOW_SECONDS", 600)
        global_max = _int_env("PEROLGO_RATE_GLOBAL_MAX", 30)
        global_window = _int_env("PEROLGO_RATE_GLOBAL_WINDOW_SECONDS", 3600)

        now = time.monotonic()
        ip = self._client_ip(request)

        with self._lock:
            # Prune global window
            self._prune(self._global, now - global_window)
            if len(self._global) >= global_max:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Límite temporal de eventos alcanzado. Inténtalo más tarde.",
                )

            # Prune this IP bucket and opportunistically drop empty buckets
            ip_cutoff = now - ip_window
            bucket = self._per_ip.get(ip)
            if bucket is None:
                bucket = deque()
                self._per_ip[ip] = bucket
            self._prune(bucket, ip_cutoff)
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

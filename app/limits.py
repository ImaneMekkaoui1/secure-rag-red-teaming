"""Limites locales pour le processus unique du laboratoire."""
from collections import defaultdict, deque
from contextlib import contextmanager
from threading import BoundedSemaphore, Lock
from time import monotonic

from fastapi import HTTPException
from starlette.responses import JSONResponse

from app.settings import MAX_BYTES


class Quotas:
    def __init__(self):
        self.events = defaultdict(deque)
        self.lock = Lock()
        self.slots = BoundedSemaphore(2)

    def check(self, key, limit):
        with self.lock:
            now = monotonic()
            events = self.events[key]
            while events and events[0] <= now - 60:
                events.popleft()
            if len(events) >= limit:
                raise HTTPException(429, "Quota atteint. Réessayez dans une minute.",
                                    headers={"Retry-After": "60"})
            events.append(now)

    @contextmanager
    def work(self):
        if not self.slots.acquire(blocking=False):
            raise HTTPException(429, "Serveur occupé. Réessayez plus tard.")
        try:
            yield
        finally:
            self.slots.release()


class BodyLimit:
    """Plafond avant le décodage JSON et multipart, y compris en transfert segmenté."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        limit = MAX_BYTES + 64 * 1024 if scope["path"] == "/api/documents" else 16 * 1024
        body = bytearray()
        while True:
            part = await receive()
            if part["type"] == "http.disconnect":
                return
            body.extend(part.get("body", b""))
            if len(body) > limit:
                error = JSONResponse({"detail": "Requête trop volumineuse."}, status_code=413)
                return await error(scope, receive, send)
            if not part.get("more_body"):
                break

        sent = False

        async def buffered():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, buffered, send)

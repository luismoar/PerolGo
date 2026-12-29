import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any

METADATA_TOKEN_URL = (
    "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
)


class _TokenProvider:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._token = ""
        self._expires_at = 0.0

    def get_token(self) -> str:
        env_token = os.getenv("GOOGLE_ACCESS_TOKEN")
        if env_token:
            return env_token
        with self._lock:
            now = time.time()
            if self._token and now < self._expires_at - 60:
                return self._token
            req = urllib.request.Request(
                METADATA_TOKEN_URL,
                headers={"Metadata-Flavor": "Google"},
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            self._token = data["access_token"]
            self._expires_at = now + float(data.get("expires_in", 300))
            return self._token


class FirestoreRestStore:
    """
    Lightweight, zero-dependency Firestore REST v1 store for PerolGo.
    Stores each event (with its participants and items) as a document in
    `events/{event_id}`, plus `meta/state` for integer ID counters.
    """

    def __init__(self, project_id: str, database_id: str) -> None:
        self.project_id = project_id
        self.database_id = database_id
        self.base_url = (
            f"https://firestore.googleapis.com/v1/projects/{project_id}"
            f"/databases/{database_id}/documents"
        )
        self._tokens = _TokenProvider()

    def _request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        url = f"{self.base_url}/{path.lstrip('/')}"
        headers = {
            "Authorization": f"Bearer {self._tokens.get_token()}",
            "Content-Type": "application/json",
            "X-Goog-User-Project": self.project_id,
        }
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Firestore {method} {path} failed ({exc.code}): {detail}") from exc

    @staticmethod
    def _encode_doc(payload: dict[str, Any]) -> dict[str, Any]:
        # Store JSON-serialized payload in a single string field to preserve
        # exact int/null/bool types cleanly without verbose Firestore value trees.
        return {"fields": {"payload": {"stringValue": json.dumps(payload, ensure_ascii=False)}}}

    @staticmethod
    def _decode_doc(doc: dict[str, Any]) -> dict[str, Any]:
        raw = doc.get("fields", {}).get("payload", {}).get("stringValue", "{}")
        return json.loads(raw)

    def get_meta(self) -> dict[str, Any] | None:
        doc = self._request("GET", "meta/state")
        return self._decode_doc(doc) if doc else None

    def save_meta(self, meta: dict[str, Any]) -> None:
        self._request("PATCH", "meta/state", self._encode_doc(meta))

    def list_events(self) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        page_token: str | None = None
        while True:
            path = "events?pageSize=200"
            if page_token:
                path += f"&pageToken={page_token}"
            res = self._request("GET", path)
            if not res:
                break
            for doc in res.get("documents", []):
                events.append(self._decode_doc(doc))
            page_token = res.get("nextPageToken")
            if not page_token:
                break
        return events

    def get_event(self, event_id: int) -> dict[str, Any] | None:
        doc = self._request("GET", f"events/{event_id}")
        return self._decode_doc(doc) if doc else None

    def save_event(self, event_data: dict[str, Any]) -> None:
        eid = event_data["id"]
        self._request("PATCH", f"events/{eid}", self._encode_doc(event_data))

    def delete_event(self, event_id: int) -> None:
        self._request("DELETE", f"events/{event_id}")

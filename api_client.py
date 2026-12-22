import time
from typing import Any, Optional

import requests


class ExternalAPIError(Exception):
    """Raised when communicating with an external REST database API fails."""


class ExternalAPIClient:
    """Generic REST API client supporting Bearer tokens, API keys, and Supabase-like endpoints."""

    def __init__(self, settings: dict[str, Any], timeout: int = 8) -> None:
        self.base_url = (settings.get("api_base_url") or "").strip().rstrip("/")
        self.api_key = (settings.get("api_key") or "").strip()
        self.auth_header_name = (settings.get("auth_header_name") or "Authorization").strip()
        self.auth_prefix = (settings.get("auth_prefix") or "").strip()
        self.health_endpoint = self._normalize(settings.get("health_endpoint"), "/health")
        self.notes_endpoint = self._normalize(settings.get("notes_endpoint"), "/notes")
        self.transactions_endpoint = self._normalize(settings.get("transactions_endpoint"), "/transactions")
        self.events_endpoint = self._normalize(settings.get("events_endpoint"), "/events")
        self.timeout = timeout

    @staticmethod
    def _normalize(endpoint: Optional[str], default: str) -> str:
        path = (endpoint or default).strip()
        return path if path.startswith("/") else f"/{path}"

    def _validate_configured(self) -> None:
        if not self.base_url:
            raise ExternalAPIError("لم يتم تحديد رابط الـ API الأساسي (Base URL) في إعدادات الربط الخارجي.")
        if not (self.base_url.startswith("http://") or self.base_url.startswith("https://")):
            raise ExternalAPIError("رابط الـ API يجب أن يبدأ بـ http:// أو https://")

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if self.api_key:
            value = f"{self.auth_prefix} {self.api_key}".strip() if self.auth_prefix else self.api_key
            headers[self.auth_header_name] = value
            # Also support apikey header if user connects to Supabase
            if self.auth_header_name.lower() == "authorization" and self.auth_prefix.lower() == "bearer":
                headers["apikey"] = self.api_key
        return headers

    def _url(self, endpoint: str, item_id: Optional[Any] = None) -> str:
        if item_id is not None:
            return f"{self.base_url}{endpoint}/{item_id}"
        return f"{self.base_url}{endpoint}"

    def _request(self, method: str, endpoint: str, item_id: Optional[Any] = None, json_data: Any = None, params: Any = None) -> Any:
        self._validate_configured()
        url = self._url(endpoint, item_id)
        try:
            response = requests.request(
                method=method,
                url=url,
                headers=self._headers(),
                json=json_data,
                params=params,
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            raise ExternalAPIError(f"انتهت مهلة الاتصال بالخادم الخارجي ({url}).") from exc
        except requests.exceptions.ConnectionError as exc:
            raise ExternalAPIError(f"تعذر الوصول إلى الخادم الخارجي ({url}). تأكد من الرابط أو تشغيل الخدمة.") from exc
        except requests.RequestException as exc:
            raise ExternalAPIError(f"خطأ في طلب الشبكة: {exc}") from exc

        if response.status_code >= 400:
            snippet = response.text.strip()[:220]
            raise ExternalAPIError(f"رفض الخادم الخارجي الطلب (HTTP {response.status_code}): {snippet}")

        if not response.text.strip():
            return {}
        try:
            return response.json()
        except ValueError:
            return {"raw": response.text.strip()[:500]}

    @staticmethod
    def _extract_list(payload: Any, fallback_key: str) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [x for x in payload if isinstance(x, dict)]
        if isinstance(payload, dict):
            if isinstance(payload.get("data"), list):
                return [x for x in payload["data"] if isinstance(x, dict)]
            if isinstance(payload.get("items"), list):
                return [x for x in payload["items"] if isinstance(x, dict)]
            if isinstance(payload.get(fallback_key), list):
                return [x for x in payload[fallback_key] if isinstance(x, dict)]
        return []

    def test_connection(self) -> dict[str, Any]:
        self._validate_configured()
        start = time.perf_counter()
        tried_url = self._url(self.health_endpoint)
        try:
            response = requests.get(tried_url, headers=self._headers(), timeout=self.timeout)
            # Fall back to checking notes endpoint if /health returns 404
            if response.status_code == 404 and self.health_endpoint != self.notes_endpoint:
                tried_url = self._url(self.notes_endpoint)
                response = requests.get(tried_url, headers=self._headers(), timeout=self.timeout)
        except requests.RequestException as exc:
            raise ExternalAPIError(f"فشل الاتصال بـ {tried_url}: {exc}") from exc

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        ok = 200 <= response.status_code < 300
        return {
            "ok": ok,
            "url": tried_url,
            "status_code": response.status_code,
            "latency_ms": elapsed_ms,
            "preview": response.text.strip()[:300],
        }

    # ---- Notes API ----
    def list_notes(self) -> list[dict[str, Any]]:
        data = self._request("GET", self.notes_endpoint)
        return self._extract_list(data, "notes")

    def create_note(self, payload: dict[str, Any]) -> Any:
        return self._request("POST", self.notes_endpoint, json_data=payload)

    def update_note(self, note_id: Any, payload: dict[str, Any]) -> Any:
        return self._request("PUT", self.notes_endpoint, item_id=note_id, json_data=payload)

    def delete_note(self, note_id: Any) -> Any:
        return self._request("DELETE", self.notes_endpoint, item_id=note_id)

    # ---- Transactions API ----
    def list_transactions(self) -> list[dict[str, Any]]:
        data = self._request("GET", self.transactions_endpoint)
        return self._extract_list(data, "transactions")

    def create_transaction(self, payload: dict[str, Any]) -> Any:
        return self._request("POST", self.transactions_endpoint, json_data=payload)

    def update_transaction(self, tx_id: Any, payload: dict[str, Any]) -> Any:
        return self._request("PUT", self.transactions_endpoint, item_id=tx_id, json_data=payload)

    def delete_transaction(self, tx_id: Any) -> Any:
        return self._request("DELETE", self.transactions_endpoint, item_id=tx_id)

    # ---- Events API ----
    def list_events(self) -> list[dict[str, Any]]:
        data = self._request("GET", self.events_endpoint)
        return self._extract_list(data, "events")

    def create_event(self, payload: dict[str, Any]) -> Any:
        return self._request("POST", self.events_endpoint, json_data=payload)

    def update_event(self, event_id: Any, payload: dict[str, Any]) -> Any:
        return self._request("PUT", self.events_endpoint, item_id=event_id, json_data=payload)

    def delete_event(self, event_id: Any) -> Any:
        return self._request("DELETE", self.events_endpoint, item_id=event_id)

    # ---- Bulk Push / Pull Sync ----
    def push_all(self, notes: list[dict[str, Any]], transactions: list[dict[str, Any]], events: list[dict[str, Any]]) -> dict[str, int]:
        pushed = {"notes": 0, "transactions": 0, "events": 0}
        for n in notes:
            self.create_note(
                {
                    "title": n["title"],
                    "content": n["content"],
                    "category": n["category"],
                    "is_pinned": bool(n.get("is_pinned")),
                    "created_at": n.get("created_at"),
                    "updated_at": n.get("updated_at"),
                }
            )
            pushed["notes"] += 1
        for tx in transactions:
            self.create_transaction(
                {
                    "tx_type": tx["tx_type"],
                    "title": tx["title"],
                    "amount": float(tx["amount"]),
                    "category": tx["category"],
                    "tx_date": tx["tx_date"],
                    "description": tx.get("description", ""),
                    "created_at": tx.get("created_at"),
                    "updated_at": tx.get("updated_at"),
                }
            )
            pushed["transactions"] += 1
        for ev in events:
            self.create_event(
                {
                    "title": ev["title"],
                    "event_date": ev["event_date"],
                    "category": ev["category"],
                    "priority": ev["priority"],
                    "is_recurring": bool(ev.get("is_recurring")),
                    "notes": ev.get("notes", ""),
                    "created_at": ev.get("created_at"),
                    "updated_at": ev.get("updated_at"),
                }
            )
            pushed["events"] += 1
        return pushed

    def pull_all(self) -> dict[str, list[dict[str, Any]]]:
        return {
            "notes": self.list_notes(),
            "transactions": self.list_transactions(),
            "events": self.list_events(),
        }

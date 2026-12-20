"""Camofox execution adapter for RAZOR.

The adapter translates RAZOR's stable operation contract to the existing
Camofox REST API. It does not own permissions, tenant policy, approvals, or
workflow decisions; those remain in RazorOperator and EmpireOS governance.
"""
from __future__ import annotations

from threading import RLock
from typing import Any, Mapping
from urllib.parse import urlsplit

import httpx

from .core import ActionKind, ActionRequest, BrowserSession


class CamofoxAdapter:
    name = "camofox"

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None = None,
        timeout: float = 30.0,
        client: Any | None = None,
    ) -> None:
        parsed = urlsplit(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Camofox base_url must be an absolute HTTP(S) URL")
        if parsed.username or parsed.password:
            raise ValueError("Credentials must not be embedded in Camofox base_url")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = client or httpx.Client(headers=headers, timeout=timeout)
        self._owns_client = client is None
        self._tabs: dict[str, str] = {}
        self._lock = RLock()

    def execute(
        self, *, session: BrowserSession, request: ActionRequest
    ) -> Mapping[str, Any]:
        with self._lock:
            return self._execute_locked(session=session, request=request)

    def _execute_locked(
        self, *, session: BrowserSession, request: ActionRequest
    ) -> Mapping[str, Any]:
            if session.backend != self.name:
                raise ValueError("Session backend does not match Camofox adapter")
            kind = request.kind
            if kind == ActionKind.NAVIGATE:
                if not request.url:
                    raise ValueError("navigate requires url")
                self._validate_target_url(request.url)
                tab_id = self._tabs.get(session.session_id)
                if not tab_id:
                    data = self._request(
                        "POST", "/tabs",
                        body={
                            "userId": session.backend_user_id,
                            "listItemId": session.backend_session_key,
                            "url": request.url,
                        },
                    )
                    tab_id = data.get("tabId")
                    if not isinstance(tab_id, str) or not tab_id:
                        raise RuntimeError("Camofox did not return a tabId")
                    self._tabs[session.session_id] = tab_id
                    return {"url": data.get("url", request.url), "tab_id": tab_id}
                data = self._request(
                    "POST", f"/tabs/{tab_id}/navigate",
                    body={"userId": session.backend_user_id, "url": request.url},
                )
                return {"url": data.get("url", request.url), "title": data.get("title", "")}
    
            tab_id = self._tabs.get(session.session_id)
            if not tab_id:
                if kind == ActionKind.OBSERVE:
                    data = self._request(
                        "POST", "/tabs",
                        body={
                            "userId": session.backend_user_id,
                            "listItemId": session.backend_session_key,
                            "url": "about:blank",
                        },
                    )
                    tab_id = data.get("tabId")
                    if not isinstance(tab_id, str) or not tab_id:
                        raise RuntimeError("Camofox did not return a tabId")
                    self._tabs[session.session_id] = tab_id
                else:
                    raise RuntimeError("No active browser tab; navigate first")
    
            if kind == ActionKind.OBSERVE:
                data = self._request(
                    "GET", f"/tabs/{tab_id}/snapshot",
                    params={"userId": session.backend_user_id},
                )
                return {
                    "snapshot": data.get("snapshot", ""),
                    "element_count": data.get("refsCount", 0),
                }
            if kind == ActionKind.CLICK:
                if not request.element_ref:
                    raise ValueError("click requires element_ref")
                data = self._request(
                    "POST", f"/tabs/{tab_id}/click",
                    body={
                        "userId": session.backend_user_id,
                        "ref": request.element_ref.lstrip("@"),
                    },
                )
                return {"clicked": request.element_ref, "url": data.get("url", "")}
            if kind == ActionKind.TYPE:
                if not request.element_ref or request.text is None:
                    raise ValueError("type requires element_ref and text")
                self._request(
                    "POST", f"/tabs/{tab_id}/type",
                    body={
                        "userId": session.backend_user_id,
                        "ref": request.element_ref.lstrip("@"),
                        "text": request.text,
                    },
                )
                return {"typed": True, "element_ref": request.element_ref}
            if kind == ActionKind.SCROLL:
                if request.direction not in {"up", "down", "left", "right"}:
                    raise ValueError("scroll direction must be up, down, left or right")
                self._request(
                    "POST", f"/tabs/{tab_id}/scroll",
                    body={"userId": session.backend_user_id, "direction": request.direction},
                )
                return {"scrolled": request.direction}
            if kind == ActionKind.PRESS:
                if not request.key:
                    raise ValueError("press requires key")
                self._request(
                    "POST", f"/tabs/{tab_id}/press",
                    body={"userId": session.backend_user_id, "key": request.key},
                )
                return {"pressed": request.key}
            if kind == ActionKind.BACK:
                data = self._request(
                    "POST", f"/tabs/{tab_id}/back",
                    body={"userId": session.backend_user_id},
                )
                return {"url": data.get("url", "")}
    
            raise NotImplementedError(
                f"Camofox adapter does not implement {kind.value}; no fallback is attempted"
            )
    
    def close(self, *, session: BrowserSession) -> None:
        with self._lock:
            try:
                self._request("DELETE", f"/sessions/{session.backend_user_id}")
            finally:
                self._tabs.pop(session.session_id, None)

    def close_client(self) -> None:
        """Close the underlying HTTP client only when the adapter created it."""
        if self._owns_client:
            self._client.close()

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        response = self._client.request(
            method,
            f"{self.base_url}{path}",
            json=body,
            params=params,
            timeout=self.timeout,
        )
        response.raise_for_status()
        if not response.content:
            return {}
        data = response.json()
        if not isinstance(data, dict):
            raise RuntimeError("Camofox returned a non-object response")
        return data

    @staticmethod
    def _validate_target_url(url: str) -> None:
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Only absolute HTTP(S) navigation URLs are allowed")
        if parsed.username or parsed.password:
            raise ValueError("Navigation URLs must not contain embedded credentials")

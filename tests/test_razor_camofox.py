from __future__ import annotations

import pytest

from empire_os.razor.camofox import CamofoxAdapter
from empire_os.razor.core import ActionKind, ActionRequest, BrowserSessionRegistry


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload
        self.content = b"{}"

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class FakeHttpClient:
    def __init__(self):
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        if url.endswith("/tabs"):
            return FakeResponse({"tabId": "tab-123", "url": kwargs["json"]["url"]})
        if url.endswith("/snapshot"):
            return FakeResponse({"snapshot": "Page heading", "refsCount": 1})
        if url.endswith("/sessions/razor"):
            return FakeResponse({})
        return FakeResponse({"ok": True, "url": "https://example.com"})


def make_session():
    return BrowserSessionRegistry().create(
        tenant_id="tenant-1", actor_id="jev", backend="camofox",
    )


def test_navigate_creates_tenant_scoped_camofox_tab_then_observes():
    client = FakeHttpClient()
    adapter = CamofoxAdapter(base_url="http://localhost:9377", client=client)
    session = make_session()

    nav = adapter.execute(
        session=session,
        request=ActionRequest(
            tenant_id=session.tenant_id, actor_id=session.actor_id,
            session_id=session.session_id, kind=ActionKind.NAVIGATE,
            url="https://example.com",
        ),
    )
    snapshot = adapter.execute(
        session=session,
        request=ActionRequest(
            tenant_id=session.tenant_id, actor_id=session.actor_id,
            session_id=session.session_id, kind=ActionKind.OBSERVE,
        ),
    )

    assert nav["tab_id"] == "tab-123"
    assert snapshot == {"snapshot": "Page heading", "element_count": 1}
    create_call = client.calls[0]
    assert create_call[0] == "POST"
    assert create_call[1].endswith("/tabs")
    assert create_call[2]["json"]["userId"] == session.backend_user_id
    assert create_call[2]["json"]["listItemId"] == session.backend_session_key


def test_navigation_rejects_non_http_schemes_before_network_call():
    client = FakeHttpClient()
    adapter = CamofoxAdapter(base_url="http://localhost:9377", client=client)
    session = make_session()

    with pytest.raises(ValueError):
        adapter.execute(
            session=session,
            request=ActionRequest(
                tenant_id=session.tenant_id, actor_id=session.actor_id,
                session_id=session.session_id, kind=ActionKind.NAVIGATE,
                url="file:///etc/passwd",
            ),
        )
    assert client.calls == []


def test_unsupported_action_fails_without_fallback():
    client = FakeHttpClient()
    adapter = CamofoxAdapter(base_url="http://localhost:9377", client=client)
    session = make_session()

    with pytest.raises(NotImplementedError):
        adapter.execute(
            session=session,
            request=ActionRequest(
                tenant_id=session.tenant_id, actor_id=session.actor_id,
                session_id=session.session_id, kind=ActionKind.PURCHASE,
            ),
        )
    assert client.calls == []

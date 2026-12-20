from __future__ import annotations

import pytest

from empire_os.razor.core import (
    ActionKind,
    ActionRequest,
    ApprovalRequiredError,
    AuthorizationDeniedError,
    BrowserSessionRegistry,
    RazorOperator,
    SessionIsolationError,
)


class AllowGovernance:
    def authorize(self, *, request):
        return request.kind != ActionKind.PURCHASE or request.approval_ref == "approved-purchase"


class DenyGovernance:
    def authorize(self, *, request):
        return False


class FakeAdapter:
    name = "fake"

    def __init__(self):
        self.calls = []
        self.closed = []

    def execute(self, *, session, request):
        self.calls.append((session, request))
        return {"observed": True, "tenant": session.tenant_id, "snapshot": "private page content"}

    def close(self, *, session):
        self.closed.append(session.session_id)


def test_session_identity_is_tenant_scoped_and_random():
    registry = BrowserSessionRegistry()
    a = registry.create(tenant_id="tenant-a", actor_id="agent", backend="fake")
    b = registry.create(tenant_id="tenant-b", actor_id="agent", backend="fake")
    assert a.backend_user_id != b.backend_user_id
    assert a.backend_session_key != b.backend_session_key
    with pytest.raises(SessionIsolationError):
        registry.get(a.session_id, tenant_id="tenant-b", actor_id="agent")


def test_high_impact_action_requires_explicit_approval():
    adapter = FakeAdapter()
    operator = RazorOperator(governance=AllowGovernance(), adapters={"fake": adapter})
    session = operator.open_session(tenant_id="t1", actor_id="jev", backend="fake")
    request = ActionRequest(
        tenant_id="t1", actor_id="jev", session_id=session.session_id,
        kind=ActionKind.PURCHASE,
    )
    with pytest.raises(ApprovalRequiredError):
        operator.execute(request)
    assert adapter.calls == []


def test_governance_denial_prevents_backend_execution():
    adapter = FakeAdapter()
    operator = RazorOperator(governance=DenyGovernance(), adapters={"fake": adapter})
    session = operator.open_session(tenant_id="t1", actor_id="jev", backend="fake")
    request = ActionRequest(
        tenant_id="t1", actor_id="jev", session_id=session.session_id,
        kind=ActionKind.OBSERVE,
    )
    with pytest.raises(AuthorizationDeniedError):
        operator.execute(request)
    assert adapter.calls == []


def test_authorized_action_executes_and_audits():
    adapter = FakeAdapter()
    events = []
    operator = RazorOperator(
        governance=AllowGovernance(), adapters={"fake": adapter}, audit_sink=events.append,
    )
    session = operator.open_session(tenant_id="t1", actor_id="jev", backend="fake")
    result = operator.execute(ActionRequest(
        tenant_id="t1", actor_id="jev", session_id=session.session_id,
        kind=ActionKind.OBSERVE,
    ))
    assert result.success is True
    assert result.data["tenant"] == "t1"
    assert [event["event"] for event in events] == ["session_opened", "action_completed"]
    assert "private page content" not in str(events)
    assert "snapshot" not in events[-1]["payload"]


def test_session_close_is_tenant_scoped():
    adapter = FakeAdapter()
    operator = RazorOperator(governance=AllowGovernance(), adapters={"fake": adapter})
    session = operator.open_session(tenant_id="t1", actor_id="jev", backend="fake")
    with pytest.raises(SessionIsolationError):
        operator.close_session(
            session_id=session.session_id, tenant_id="t2", actor_id="jev",
        )
    operator.close_session(
        session_id=session.session_id, tenant_id="t1", actor_id="jev",
    )
    assert adapter.closed == [session.session_id]

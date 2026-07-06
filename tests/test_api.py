import pytest
from httpx import AsyncClient


def get_headers(
    workspace_id: str = "ws_test",
    user_id: str = "usr_test",
    permissions: list[str] | None = None,
):
    perms = ",".join(permissions or ["approval:read", "approval:create", "approval:decide", "approval:cancel"])
    return {
        "X-Workspace-Id": workspace_id,
        "X-User-Id": user_id,
        "X-User-Actions": perms,
    }


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_ready(client: AsyncClient):
    response = await client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


@pytest.mark.asyncio
async def test_create_approval_request(client: AsyncClient):
    headers = get_headers()
    body = {
        "source_type": "publication",
        "source_id": "pub_123",
        "title": "Instagram reel draft",
        "description": "Needs final approval",
        "reviewer_user_ids": ["usr_1", "usr_2"],
    }
    response = await client.post(
        "/api/v1/workspaces/ws_test/approval-requests",
        json=body,
        headers=headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["source_type"] == "publication"
    assert data["source_id"] == "pub_123"
    assert data["title"] == "Instagram reel draft"
    assert data["status"] == "pending"
    assert len(data["reviewers"]) == 2


@pytest.mark.asyncio
async def test_create_with_idempotency_key(client: AsyncClient):
    headers = get_headers()
    headers["Idempotency-Key"] = "idem_123"
    body = {
        "source_type": "publication",
        "source_id": "pub_123",
        "title": "Instagram reel draft",
        "reviewer_user_ids": ["usr_1"],
    }
    resp1 = await client.post(
        "/api/v1/workspaces/ws_test/approval-requests",
        json=body,
        headers=headers,
    )
    assert resp1.status_code == 201

    resp2 = await client.post(
        "/api/v1/workspaces/ws_test/approval-requests",
        json=body,
        headers=headers,
    )
    assert resp2.status_code == 201
    assert resp1.json()["id"] == resp2.json()["id"]


@pytest.mark.asyncio
async def test_list_approval_requests(client: AsyncClient):
    headers = get_headers()
    body = {
        "source_type": "scenario",
        "source_id": "scn_1",
        "title": "Test",
        "reviewer_user_ids": ["usr_1"],
    }
    await client.post(
        "/api/v1/workspaces/ws_test/approval-requests",
        json=body,
        headers=headers,
    )
    response = await client.get(
        "/api/v1/workspaces/ws_test/approval-requests",
        headers=headers,
    )
    assert response.status_code == 200
    assert len(response.json()) >= 1


@pytest.mark.asyncio
async def test_get_single_approval_request(client: AsyncClient):
    headers = get_headers()
    body = {
        "source_type": "edit",
        "source_id": "ed_1",
        "title": "Test Edit",
        "reviewer_user_ids": ["usr_1"],
    }
    create_resp = await client.post(
        "/api/v1/workspaces/ws_test/approval-requests",
        json=body,
        headers=headers,
    )
    request_id = create_resp.json()["id"]
    response = await client.get(
        f"/api/v1/workspaces/ws_test/approval-requests/{request_id}",
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["id"] == request_id


@pytest.mark.asyncio
async def test_approve_request(client: AsyncClient):
    headers = get_headers()
    body = {
        "source_type": "publication",
        "source_id": "pub_approve",
        "title": "Approve Test",
        "reviewer_user_ids": ["usr_1"],
    }
    create_resp = await client.post(
        "/api/v1/workspaces/ws_test/approval-requests",
        json=body,
        headers=headers,
    )
    request_id = create_resp.json()["id"]
    response = await client.post(
        f"/api/v1/workspaces/ws_test/approval-requests/{request_id}/approve",
        json={"comment": "Looks good"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "approved"


@pytest.mark.asyncio
async def test_reject_request(client: AsyncClient):
    headers = get_headers()
    body = {
        "source_type": "scenario",
        "source_id": "scn_reject",
        "title": "Reject Test",
        "reviewer_user_ids": ["usr_1"],
    }
    create_resp = await client.post(
        "/api/v1/workspaces/ws_test/approval-requests",
        json=body,
        headers=headers,
    )
    request_id = create_resp.json()["id"]
    response = await client.post(
        f"/api/v1/workspaces/ws_test/approval-requests/{request_id}/reject",
        json={"reason": "Brand tone is wrong"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"


@pytest.mark.asyncio
async def test_cancel_request(client: AsyncClient):
    headers = get_headers()
    body = {
        "source_type": "external",
        "source_id": "ext_cancel",
        "title": "Cancel Test",
        "reviewer_user_ids": ["usr_1"],
    }
    create_resp = await client.post(
        "/api/v1/workspaces/ws_test/approval-requests",
        json=body,
        headers=headers,
    )
    request_id = create_resp.json()["id"]
    response = await client.post(
        f"/api/v1/workspaces/ws_test/approval-requests/{request_id}/cancel",
        json={"reason": "Draft was removed"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_cannot_transition_after_terminal(client: AsyncClient):
    headers = get_headers()
    body = {
        "source_type": "publication",
        "source_id": "pub_terminal",
        "title": "Terminal Test",
        "reviewer_user_ids": ["usr_1"],
    }
    create_resp = await client.post(
        "/api/v1/workspaces/ws_test/approval-requests",
        json=body,
        headers=headers,
    )
    request_id = create_resp.json()["id"]
    await client.post(
        f"/api/v1/workspaces/ws_test/approval-requests/{request_id}/approve",
        json={},
        headers=headers,
    )
    response = await client.post(
        f"/api/v1/workspaces/ws_test/approval-requests/{request_id}/reject",
        json={"reason": "Too late"},
        headers=headers,
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_workspace_isolation(client: AsyncClient):
    headers_ws1 = get_headers(workspace_id="ws_1")
    headers_ws2 = get_headers(workspace_id="ws_2")
    body = {
        "source_type": "publication",
        "source_id": "pub_iso",
        "title": "Isolation Test",
        "reviewer_user_ids": ["usr_1"],
    }
    create_resp = await client.post(
        "/api/v1/workspaces/ws_1/approval-requests",
        json=body,
        headers=headers_ws1,
    )
    request_id = create_resp.json()["id"]
    response = await client.get(
        f"/api/v1/workspaces/ws_2/approval-requests/{request_id}",
        headers=headers_ws2,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_missing_auth_headers(client: AsyncClient):
    response = await client.post(
        "/api/v1/workspaces/ws_test/approval-requests",
        json={
            "source_type": "publication",
            "source_id": "pub_1",
            "title": "Test",
            "reviewer_user_ids": ["usr_1"],
        },
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_missing_permission(client: AsyncClient):
    headers = get_headers(permissions=["approval:read"])
    body = {
        "source_type": "publication",
        "source_id": "pub_perm",
        "title": "Perm Test",
        "reviewer_user_ids": ["usr_1"],
    }
    response = await client.post(
        "/api/v1/workspaces/ws_test/approval-requests",
        json=body,
        headers=headers,
    )
    assert response.status_code == 403

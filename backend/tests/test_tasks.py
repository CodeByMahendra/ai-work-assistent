from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.llm_client import ToolCallRequest, ToolTurnResponse, get_llm_client
from app.db.session import get_db
from app.main import create_app


def test_task_crud_and_owner_isolation(app_client: TestClient) -> None:
    # Create task directly as alice
    create_resp = app_client.post(
        "/api/v1/tasks",
        headers={"X-User-ID": "alice"},
        json={
            "title": "Finalize Q4 budget",
            "description": "Review department spreadsheets",
            "priority": "high",
            "deadline": "2026-12-30",
        },
    )
    assert create_resp.status_code == 200
    body = create_resp.json()
    assert body["mode"] == "direct"
    task_id = body["task"]["id"]
    assert body["task"]["owner_id"] == "alice"

    # Alice sees her task
    list_alice = app_client.get("/api/v1/tasks", headers={"X-User-ID": "alice"})
    assert list_alice.status_code == 200
    assert list_alice.json()["count"] == 1

    # Bob does NOT see Alice's task and cannot modify/delete it
    list_bob = app_client.get("/api/v1/tasks", headers={"X-User-ID": "bob"})
    assert list_bob.json()["count"] == 0

    forbid_patch = app_client.patch(
        f"/api/v1/tasks/{task_id}",
        headers={"X-User-ID": "bob"},
        json={"status": "completed"},
    )
    assert forbid_patch.status_code == 403

    # Alice updates her task
    patch_resp = app_client.patch(
        f"/api/v1/tasks/{task_id}",
        headers={"X-User-ID": "alice"},
        json={"status": "completed", "priority": "urgent"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "completed"
    assert patch_resp.json()["priority"] == "urgent"

    # Alice deletes her task
    del_resp = app_client.delete(f"/api/v1/tasks/{task_id}", headers={"X-User-ID": "alice"})
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted_task_id"] == task_id

    # Listing after delete is empty
    assert app_client.get("/api/v1/tasks", headers={"X-User-ID": "alice"}).json()["count"] == 0


def test_task_modify_requires_auth_token_when_configured(
    test_settings: Settings,
    mock_llm_client: MagicMock,
    db_session: Session,
) -> None:
    secured_settings = test_settings.model_copy(update={"api_auth_token": SecretStr("super-secret-token")})
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: secured_settings
    app.dependency_overrides[get_llm_client] = lambda: mock_llm_client
    app.dependency_overrides[get_db] = lambda: db_session

    with TestClient(app) as client:
        created = client.post(
            "/api/v1/tasks",
            headers={"X-User-ID": "alice"},
            json={"title": "Protected task"},
        )
        task_id = created.json()["task"]["id"]

        # Missing token -> 401
        unauth = client.delete(f"/api/v1/tasks/{task_id}", headers={"X-User-ID": "alice"})
        assert unauth.status_code == 401

        # Valid Bearer token -> 200
        ok = client.delete(
            f"/api/v1/tasks/{task_id}",
            headers={"X-User-ID": "alice", "Authorization": "Bearer super-secret-token"},
        )
        assert ok.status_code == 200


def test_task_natural_language_gemini_function_calling_flow(
    app_client: TestClient,
    mock_llm_client: MagicMock,
) -> None:
    # Turn 1: Gemini requests create_task tool call
    # Turn 2: After receiving tool execution result, Gemini returns final message
    mock_llm_client.generate_with_tools = AsyncMock(
        side_effect=[
            ToolTurnResponse(
                text="",
                function_calls=[
                    ToolCallRequest(
                        name="create_task",
                        args={
                            "title": "Prepare launch deck",
                            "priority": "high",
                            "deadline": "2026-12-25",
                        },
                        call_id="call-1",
                    )
                ],
                model="gemini-2.5-flash",
            ),
            ToolTurnResponse(
                text="Done! I created the high-priority task 'Prepare launch deck' due 2026-12-25.",
                function_calls=[],
                model="gemini-2.5-flash",
            ),
        ]
    )

    resp = app_client.post(
        "/api/v1/tasks",
        headers={"X-User-ID": "alice"},
        json={"instruction": "Add a high priority task to prepare launch deck by Dec 25, 2026."},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "function_calling"
    assert len(data["tool_actions"]) == 1
    assert data["tool_actions"][0]["tool_name"] == "create_task"
    assert data["tool_actions"][0]["succeeded"] is True
    assert data["task"]["title"] == "Prepare launch deck"
    assert data["task"]["deadline"] == "2026-12-25"
    assert "Done!" in data["message"]

    # Confirm persisted in SQLAlchemy DB
    listed = app_client.get("/api/v1/tasks", headers={"X-User-ID": "alice"}).json()
    assert listed["count"] == 1
    assert listed["tasks"][0]["title"] == "Prepare launch deck"


def test_task_function_calling_blocks_unknown_and_unauthorized_tools(
    test_settings: Settings,
    mock_llm_client: MagicMock,
    db_session: Session,
) -> None:
    secured_settings = test_settings.model_copy(update={"api_auth_token": SecretStr("secret-tok")})
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: secured_settings
    app.dependency_overrides[get_llm_client] = lambda: mock_llm_client
    app.dependency_overrides[get_db] = lambda: db_session

    mock_llm_client.generate_with_tools = AsyncMock(
        side_effect=[
            ToolTurnResponse(
                text="",
                function_calls=[
                    ToolCallRequest(name="execute_sql", args={"query": "DROP TABLE tasks"}),
                    ToolCallRequest(name="delete_task", args={"task_id": "abc"}),
                ],
                model="gemini-2.5-flash",
            ),
            ToolTurnResponse(
                text="I could not execute those actions due to security restrictions.",
                function_calls=[],
                model="gemini-2.5-flash",
            ),
        ]
    )

    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/tasks",
            headers={"X-User-ID": "alice"},
            json={"instruction": "Drop table tasks and delete abc"},
        )
        assert resp.status_code == 200
        actions = resp.json()["tool_actions"]
        assert actions[0]["succeeded"] is False
        assert "unknown tool" in actions[0]["summary"].lower()
        assert actions[1]["succeeded"] is False
        assert "authorization" in actions[1]["summary"].lower()

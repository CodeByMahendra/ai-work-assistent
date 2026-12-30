from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, get_auth_context, require_modify_authorization
from app.config import Settings, get_settings
from app.core.llm_client import GeminiClient, get_llm_client
from app.core.prompt_manager import PromptManager, get_prompt_manager
from app.db.session import get_db
from app.modules.tasks.schemas import (
    TaskActionResponse,
    TaskCreateRequest,
    TaskDeleteResponse,
    TaskListResponse,
    TaskOut,
    TaskPriority,
    TaskStatus,
    TaskUpdateRequest,
)
from app.modules.tasks.service import TaskService
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/tasks", tags=["Smart Task Planner"])


def get_task_service(
    db: Session = Depends(get_db),
    llm_client: GeminiClient = Depends(get_llm_client),
    prompt_manager: PromptManager = Depends(get_prompt_manager),
    settings: Settings = Depends(get_settings),
) -> TaskService:
    return TaskService(
        db=db,
        llm_client=llm_client,
        prompt_manager=prompt_manager,
        settings=settings,
    )


@router.post(
    "",
    response_model=TaskActionResponse,
    summary="Create a task or run natural-language task planning via Gemini function calling",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_or_plan_task(
    request: TaskCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    service: TaskService = Depends(get_task_service),
) -> TaskActionResponse:
    return await service.create_or_plan(request, auth)


@router.get(
    "",
    response_model=TaskListResponse,
    summary="List tasks owned by the caller",
)
def list_tasks(
    status: TaskStatus | None = Query(default=None),
    priority: TaskPriority | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    service: TaskService = Depends(get_task_service),
) -> TaskListResponse:
    return service.list_tasks(auth, status=status, priority=priority, limit=limit)


@router.patch(
    "/{task_id}",
    response_model=TaskOut,
    summary="Update an existing task (requires authorization)",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def update_task(
    task_id: str,
    request: TaskUpdateRequest,
    auth: AuthContext = Depends(require_modify_authorization),
    service: TaskService = Depends(get_task_service),
) -> TaskOut:
    return service.update_task(auth, task_id, request)


@router.delete(
    "/{task_id}",
    response_model=TaskDeleteResponse,
    summary="Delete an existing task (requires authorization)",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def delete_task(
    task_id: str,
    auth: AuthContext = Depends(require_modify_authorization),
    service: TaskService = Depends(get_task_service),
) -> TaskDeleteResponse:
    return service.delete_task(auth, task_id)

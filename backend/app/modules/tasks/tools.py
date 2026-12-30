from __future__ import annotations

from typing import Any

from google.genai import types
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError
from app.db.models import TaskModel
from app.modules.tasks.schemas import (
    CreateTaskToolArgs,
    DeleteTaskToolArgs,
    ListTasksToolArgs,
    TaskOut,
    TaskPriority,
    TaskStatus,
    UpdateTaskToolArgs,
)


def build_task_gemini_tools() -> list[types.Tool]:
    """Declare safe, typed tool schemas exposed to Gemini function calling."""
    declarations = [
        types.FunctionDeclaration(
            name="create_task",
            description="Create a new task for the authenticated user.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Short task title (max 200 chars)."},
                    "description": {"type": "string", "description": "Optional detailed task description."},
                    "priority": {
                        "type": "string",
                        "enum": [p.value for p in TaskPriority],
                        "description": "Task priority level.",
                    },
                    "status": {
                        "type": "string",
                        "enum": [s.value for s in TaskStatus],
                        "description": "Initial task status.",
                    },
                    "deadline": {
                        "type": "string",
                        "description": "Optional due date in ISO format YYYY-MM-DD.",
                    },
                },
                "required": ["title"],
            },
        ),
        types.FunctionDeclaration(
            name="list_tasks",
            description="List tasks belonging to the authenticated user, with optional filters.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "status": {"type": "string", "enum": [s.value for s in TaskStatus]},
                    "priority": {"type": "string", "enum": [p.value for p in TaskPriority]},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 100},
                },
            },
        ),
        types.FunctionDeclaration(
            name="update_task",
            description="Update fields of an existing task owned by the authenticated user.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "task_id": {"type": "string", "description": "Exact ID of the task to update."},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "priority": {"type": "string", "enum": [p.value for p in TaskPriority]},
                    "status": {"type": "string", "enum": [s.value for s in TaskStatus]},
                    "deadline": {"type": "string", "description": "ISO date YYYY-MM-DD."},
                },
                "required": ["task_id"],
            },
        ),
        types.FunctionDeclaration(
            name="delete_task",
            description="Delete an existing task owned by the authenticated user.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "task_id": {"type": "string", "description": "Exact ID of the task to delete."},
                },
                "required": ["task_id"],
            },
        ),
    ]
    return [types.Tool(function_declarations=declarations)]


def _serialize_task(task: TaskModel) -> dict[str, Any]:
    return TaskOut.model_validate(task).model_dump(mode="json")


class TaskRepository:
    """Validated SQLAlchemy 2.0 CRUD layer enforcing owner scoping."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, owner_id: str, args: CreateTaskToolArgs) -> TaskModel:
        task = TaskModel(
            owner_id=owner_id,
            title=args.title.strip(),
            description=args.description.strip() if args.description else None,
            priority=args.priority.value,
            status=args.status.value,
            deadline=args.deadline,
        )
        self._db.add(task)
        self._db.commit()
        self._db.refresh(task)
        return task

    def list(
        self,
        owner_id: str,
        *,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        limit: int = 50,
    ) -> list[TaskModel]:
        stmt = select(TaskModel).where(TaskModel.owner_id == owner_id)
        if status is not None:
            stmt = stmt.where(TaskModel.status == status.value)
        if priority is not None:
            stmt = stmt.where(TaskModel.priority == priority.value)
        stmt = stmt.order_by(TaskModel.created_at.desc()).limit(limit)
        return list(self._db.scalars(stmt).all())

    def get_owned_or_raise(self, owner_id: str, task_id: str) -> TaskModel:
        task = self._db.get(TaskModel, task_id)
        if task is None:
            raise NotFoundError(f"Task '{task_id}' was not found.")
        if task.owner_id != owner_id:
            raise ForbiddenError("You do not have permission to access or modify this task.")
        return task

    def update(self, owner_id: str, task_id: str, updates: dict[str, Any]) -> TaskModel:
        task = self.get_owned_or_raise(owner_id, task_id)
        for field_name in ("title", "description", "priority", "status", "deadline"):
            if field_name not in updates:
                continue
            val = updates[field_name]
            if isinstance(val, (TaskPriority, TaskStatus)):
                val = val.value
            setattr(task, field_name, val)
        self._db.add(task)
        self._db.commit()
        self._db.refresh(task)
        return task

    def delete(self, owner_id: str, task_id: str) -> str:
        task = self.get_owned_or_raise(owner_id, task_id)
        self._db.delete(task)
        self._db.commit()
        return task_id


def execute_task_tool(
    tool_name: str,
    raw_args: dict[str, Any],
    *,
    repo: TaskRepository,
    owner_id: str,
    can_modify: bool,
) -> tuple[bool, dict[str, Any], str, list[TaskOut]]:
    """Validate arguments and execute a single Python task tool (never raw SQL)."""
    try:
        if tool_name == "create_task":
            args = CreateTaskToolArgs.model_validate(raw_args)
            created = repo.create(owner_id, args)
            out = TaskOut.model_validate(created)
            return True, {"task": _serialize_task(created)}, f"Created task '{created.title}'.", [out]

        if tool_name == "list_tasks":
            args = ListTasksToolArgs.model_validate(raw_args)
            items = repo.list(
                owner_id,
                status=args.status,
                priority=args.priority,
                limit=args.limit,
            )
            outs = [TaskOut.model_validate(t) for t in items]
            return (
                True,
                {"count": len(items), "tasks": [_serialize_task(t) for t in items]},
                f"Listed {len(items)} task(s).",
                outs,
            )

        if tool_name == "update_task":
            if not can_modify:
                return (
                    False,
                    {"error": "Unauthorized: valid credentials are required to update tasks."},
                    "Rejected update_task due to missing authorization.",
                    [],
                )
            args = UpdateTaskToolArgs.model_validate(raw_args)
            update_fields = args.model_dump(exclude_none=True, exclude={"task_id"})
            updated = repo.update(owner_id, args.task_id, update_fields)
            out = TaskOut.model_validate(updated)
            return True, {"task": _serialize_task(updated)}, f"Updated task '{updated.id}'.", [out]

        if tool_name == "delete_task":
            if not can_modify:
                return (
                    False,
                    {"error": "Unauthorized: valid credentials are required to delete tasks."},
                    "Rejected delete_task due to missing authorization.",
                    [],
                )
            args = DeleteTaskToolArgs.model_validate(raw_args)
            deleted_id = repo.delete(owner_id, args.task_id)
            return True, {"deleted_task_id": deleted_id}, f"Deleted task '{deleted_id}'.", []

        return (
            False,
            {"error": f"Unknown tool '{tool_name}'."},
            f"Rejected unknown tool '{tool_name}'.",
            [],
        )
    except ValidationError as exc:
        return (
            False,
            {"error": "Invalid tool arguments.", "details": exc.errors(include_url=False)},
            f"Validation failed for tool '{tool_name}'.",
            [],
        )
    except (NotFoundError, ForbiddenError) as exc:
        return (
            False,
            {"error": exc.message},
            f"Tool '{tool_name}' denied: {exc.message}",
            [],
        )

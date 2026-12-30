from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class TaskStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class TaskOut(BaseModel):
    """Serialized task record returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    title: str
    description: str | None = None
    priority: TaskPriority
    status: TaskStatus
    deadline: date | None = None
    created_at: datetime
    updated_at: datetime


class TaskCreateRequest(BaseModel):
    """Unified request for POST /api/v1/tasks: structured creation OR natural-language planning."""

    instruction: str | None = Field(
        default=None,
        max_length=2000,
        description="Natural language task command handled via Gemini function calling.",
    )
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM)
    status: TaskStatus = Field(default=TaskStatus.TODO)
    deadline: date | None = Field(default=None)
    model: str | None = Field(default=None)

    @model_validator(mode="after")
    def validate_mode(self) -> TaskCreateRequest:
        has_instruction = bool(self.instruction and self.instruction.strip())
        has_title = bool(self.title and self.title.strip())
        if not has_instruction and not has_title:
            raise ValueError("Provide either 'instruction' (natural language) or 'title' (direct creation).")
        if self.instruction is not None:
            self.instruction = self.instruction.strip() or None
        if self.title is not None:
            self.title = self.title.strip() or None
        return self


class TaskUpdateRequest(BaseModel):
    """Request payload for PATCH /api/v1/tasks/{task_id}."""

    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    priority: TaskPriority | None = Field(default=None)
    status: TaskStatus | None = Field(default=None)
    deadline: date | None = Field(default=None)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is not None:
            stripped = value.strip()
            if not stripped:
                raise ValueError("Task title cannot be empty.")
            return stripped
        return None


class ToolActionRecord(BaseModel):
    """Audit record of a validated Python tool executed during Gemini function calling."""

    tool_name: str
    arguments: dict[str, Any]
    succeeded: bool
    summary: str


class TaskActionResponse(BaseModel):
    """Response payload for POST /api/v1/tasks."""

    success: bool = Field(default=True)
    mode: str = Field(..., description="'direct' or 'function_calling'")
    message: str
    task: TaskOut | None = None
    tasks: list[TaskOut] = Field(default_factory=list)
    tool_actions: list[ToolActionRecord] = Field(default_factory=list)
    model: str | None = None


class TaskListResponse(BaseModel):
    """Response payload for GET /api/v1/tasks."""

    success: bool = Field(default=True)
    count: int
    tasks: list[TaskOut]


class TaskDeleteResponse(BaseModel):
    """Response payload for DELETE /api/v1/tasks/{task_id}."""

    success: bool = Field(default=True)
    deleted_task_id: str
    message: str


# ---- Strict Pydantic argument validators for Gemini function calls ----

class CreateTaskToolArgs(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM)
    status: TaskStatus = Field(default=TaskStatus.TODO)
    deadline: date | None = Field(default=None)


class ListTasksToolArgs(BaseModel):
    status: TaskStatus | None = Field(default=None)
    priority: TaskPriority | None = Field(default=None)
    limit: int = Field(default=20, ge=1, le=100)


class UpdateTaskToolArgs(BaseModel):
    task_id: str = Field(..., min_length=1, max_length=64)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    priority: TaskPriority | None = Field(default=None)
    status: TaskStatus | None = Field(default=None)
    deadline: date | None = Field(default=None)


class DeleteTaskToolArgs(BaseModel):
    task_id: str = Field(..., min_length=1, max_length=64)

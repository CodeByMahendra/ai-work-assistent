from __future__ import annotations

from google.genai import types
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext
from app.config import Settings
from app.core.guardrails import inspect_prompt_injection
from app.core.llm_client import GeminiClient
from app.core.model_config import get_module_model_config
from app.core.prompt_manager import PromptManager
from app.modules.tasks.schemas import (
    CreateTaskToolArgs,
    TaskActionResponse,
    TaskCreateRequest,
    TaskDeleteResponse,
    TaskListResponse,
    TaskOut,
    TaskPriority,
    TaskStatus,
    TaskUpdateRequest,
    ToolActionRecord,
)
from app.modules.tasks.tools import (
    TaskRepository,
    build_task_gemini_tools,
    execute_task_tool,
)

_MAX_TOOL_ROUNDS = 4


class TaskService:
    """Smart Task Planner combining SQLAlchemy CRUD with Gemini function calling."""

    def __init__(
        self,
        db: Session,
        llm_client: GeminiClient,
        prompt_manager: PromptManager,
        settings: Settings,
    ) -> None:
        self._repo = TaskRepository(db)
        self._llm_client = llm_client
        self._prompt_manager = prompt_manager
        self._settings = settings

    async def create_or_plan(
        self,
        request: TaskCreateRequest,
        auth: AuthContext,
    ) -> TaskActionResponse:
        """Create a task directly OR run the Gemini function-calling workflow for natural language."""
        if request.instruction:
            return await self._run_function_calling_loop(request.instruction, auth, model=request.model)

        # Direct structured task creation
        args = CreateTaskToolArgs(
            title=request.title or "",
            description=request.description,
            priority=request.priority,
            status=request.status,
            deadline=request.deadline,
        )
        created = self._repo.create(auth.user_id, args)
        task_out = TaskOut.model_validate(created)
        return TaskActionResponse(
            success=True,
            mode="direct",
            message=f"Task '{task_out.title}' created successfully.",
            task=task_out,
            tasks=[task_out],
        )

    async def _run_function_calling_loop(
        self,
        instruction: str,
        auth: AuthContext,
        *,
        model: str | None = None,
    ) -> TaskActionResponse:
        inspect_prompt_injection(instruction)

        rendered = self._prompt_manager.render("task_planner", {"instruction": instruction})
        tools = build_task_gemini_tools()
        model_config = get_module_model_config(self._settings, "tasks", model=model)

        conversation: list[types.Content] = [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=rendered.user_prompt)],
            )
        ]
        tool_actions: list[ToolActionRecord] = []
        touched_tasks: dict[str, TaskOut] = {}
        final_message = ""
        used_model = model_config.model

        for _ in range(_MAX_TOOL_ROUNDS):
            turn = await self._llm_client.generate_with_tools(
                contents=conversation,
                tools=tools,
                system_instruction=rendered.system_prompt,
                model_config=model_config,
                module="tasks",
            )
            used_model = turn.model or used_model

            if not turn.function_calls:
                final_message = turn.text or "Completed processing your task request."
                break

            # Append model turn requesting tool call(s)
            if turn.model_content is not None:
                conversation.append(turn.model_content)
            else:
                conversation.append(
                    types.Content(
                        role="model",
                        parts=[
                            types.Part.from_function_call(name=c.name, args=c.args)
                            for c in turn.function_calls
                        ],
                    )
                )

            response_parts: list[types.Part] = []
            for call in turn.function_calls:
                ok, payload, summary, tasks_out = execute_task_tool(
                    call.name,
                    call.args,
                    repo=self._repo,
                    owner_id=auth.user_id,
                    can_modify=auth.is_authenticated,
                )
                tool_actions.append(
                    ToolActionRecord(
                        tool_name=call.name,
                        arguments=call.args,
                        succeeded=ok,
                        summary=summary,
                    )
                )
                for item in tasks_out:
                    touched_tasks[item.id] = item

                response_parts.append(
                    types.Part.from_function_response(
                        name=call.name,
                        response=payload,
                        id=call.call_id,
                    )
                )

            conversation.append(types.Content(role="user", parts=response_parts))
        else:
            final_message = (
                "Reached maximum tool-execution rounds. Please check the executed actions below."
            )

        task_list = list(touched_tasks.values())
        return TaskActionResponse(
            success=True,
            mode="function_calling",
            message=final_message,
            task=task_list[0] if len(task_list) == 1 else None,
            tasks=task_list,
            tool_actions=tool_actions,
            model=used_model,
        )

    def list_tasks(
        self,
        auth: AuthContext,
        *,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        limit: int = 50,
    ) -> TaskListResponse:
        items = self._repo.list(
            auth.user_id,
            status=status,
            priority=priority,
            limit=limit,
        )
        serialized = [TaskOut.model_validate(t) for t in items]
        return TaskListResponse(success=True, count=len(serialized), tasks=serialized)

    def get_task(self, auth: AuthContext, task_id: str) -> TaskOut:
        return TaskOut.model_validate(self._repo.get_owned_or_raise(auth.user_id, task_id))

    def update_task(
        self,
        auth: AuthContext,
        task_id: str,
        request: TaskUpdateRequest,
    ) -> TaskOut:
        updates = request.model_dump(exclude_unset=True)
        updated = self._repo.update(auth.user_id, task_id, updates)
        return TaskOut.model_validate(updated)

    def delete_task(self, auth: AuthContext, task_id: str) -> TaskDeleteResponse:
        deleted_id = self._repo.delete(auth.user_id, task_id)
        return TaskDeleteResponse(
            success=True,
            deleted_task_id=deleted_id,
            message=f"Task '{deleted_id}' deleted successfully.",
        )

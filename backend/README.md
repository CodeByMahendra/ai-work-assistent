# AI Work Assistant — Backend (v2.0)

A modular, production-minded FastAPI backend for **AI Work Assistant**, powered directly by the official **Google Gen AI Python SDK (`google-genai`)**.

> **Architecture constraint:** Zero RAG, zero embeddings, zero vector databases, zero LangChain/LangGraph, and zero agent frameworks. All AI capabilities use direct Gemini API calls, structured JSON outputs, SSE streaming, and validated Python function calling.

---

## 1. API Modules & Endpoints

| Category | Method & Path | Purpose |
| --- | --- | --- |
| **Health** | `GET /health` | Service status, version, environment, Gemini configuration state |
| **Observability** | `GET /api/v1/usage` | Token usage (actual vs estimated), configurable cost estimates, allowed models |
| **Smart AI Chat** | `POST /api/v1/chat` | Multi-turn chat, optional DB persistence, history summarization, model allowlist |
| **Chat Streaming** | `POST /api/v1/chat/stream` | Real-time **Server-Sent Events (SSE)** streaming (`meta`, `delta`, `done`, `error`) |
| **Email Assistant** | `POST /api/v1/email/generate` | Generate, rewrite, grammar fix, shorten, expand, change tone |
| **Language Assistant** | `POST /api/v1/translation` | English ↔ Hindi, Hinglish, grammar correction, improvement, tone conversion |
| **Document Analyzer** | `POST /api/v1/document/analyze` | Direct-context (**not RAG**) summarize, explain, key points, action items, extract, Q&A |
| **Decision Assistant** | `POST /api/v1/decision/analyze` | Compare ≥2 options with pros, cons, risks, recommendation, considerations |
| **Smart Task Planner** | `POST /api/v1/tasks` | Direct task creation **or** natural-language planning via **Gemini function calling** |
| **Task List** | `GET /api/v1/tasks` | List caller's tasks with optional `status`/`priority` filters |
| **Task Update** | `PATCH /api/v1/tasks/{task_id}` | Update owned task (backend authorization enforced) |
| **Task Delete** | `DELETE /api/v1/tasks/{task_id}` | Delete owned task (backend authorization enforced) |
| **Interview Coach** | `POST /api/v1/interview/generate` | Generate questions by technology & difficulty |
| **Interview Evaluate** | `POST /api/v1/interview/evaluate` | Score candidate answer with a transparent 100-point rubric |
| **Data Extractor** | `POST /api/v1/extraction/parse` | Extract names, emails, phones, dates, amounts, orgs, tasks, entities |

OpenAPI docs: `http://localhost:8000/docs` | `http://localhost:8000/redoc` | `http://localhost:8000/openapi.json`

---

## 2. Folder Structure

```text
AI Work Assistant/
└── backend/
    ├── alembic/
    │   ├── env.py
    │   ├── script.py.mako
    │   └── versions/
    │       └── 0001_initial_schema.py
    ├── alembic.ini
    ├── app/
    │   ├── main.py                  # App factory, lifespan, CORS, size & rate-limit middleware
    │   ├── config.py                # Pydantic Settings (env + .env)
    │   ├── api/
    │   │   ├── dependencies.py      # AuthContext & backend authorization enforcement
    │   │   ├── router.py            # /api/v1 router aggregation
    │   │   └── routes/
    │   │       ├── health.py
    │   │       ├── usage.py
    │   │       ├── chat.py          # POST /chat & POST /chat/stream
    │   │       ├── email.py
    │   │       ├── translation.py
    │   │       ├── document.py
    │   │       ├── decision.py
    │   │       ├── tasks.py
    │   │       ├── interview.py
    │   │       └── extraction.py
    │   ├── core/
    │   │   ├── llm_client.py        # Singleton Gemini client (text, structured, tools, SSE stream, retry)
    │   │   ├── prompt_manager.py    # Centralized templates for all modules
    │   │   ├── model_config.py      # Allowlist validation & module generation defaults
    │   │   ├── token_tracker.py     # Actual vs estimated token usage tracker
    │   │   ├── cost_tracker.py      # Configurable per-model pricing estimator
    │   │   ├── context_manager.py   # Conversation summarization strategy
    │   │   ├── guardrails.py        # Prompt-injection signals, untrusted delimiters, rate limiter
    │   │   ├── exceptions.py        # Typed HTTP exception hierarchy & global handlers
    │   │   └── logging_config.py    # Structured logs with API key redaction
    │   ├── db/
    │   │   ├── base.py              # SQLAlchemy 2.0 DeclarativeBase
    │   │   ├── models.py            # TaskModel, ConversationModel, MessageModel
    │   │   └── session.py           # Engine, SessionLocal, get_db dependency
    │   ├── modules/
    │   │   ├── chat/
    │   │   ├── email/
    │   │   ├── translation/
    │   │   ├── document/
    │   │   ├── decision/
    │   │   ├── tasks/               # includes tools.py for Gemini function calling
    │   │   ├── interview/
    │   │   └── extraction/
    │   ├── schemas/common.py
    │   └── utils/response_formatter.py
    ├── evaluation/
    │   ├── evaluator.py             # Evaluation runner & multi-model comparison
    │   ├── metrics.py               # Schema, relevance, completeness & latency metrics
    │   └── test_cases.py            # Deterministic module test cases
    ├── tests/
    │   ├── conftest.py
    │   ├── test_health.py
    │   ├── test_chat.py
    │   ├── test_email.py
    │   ├── test_translation.py
    │   ├── test_llm_client.py
    │   ├── test_document.py
    │   ├── test_decision.py
    │   ├── test_tasks.py
    │   ├── test_interview.py
    │   ├── test_extraction.py
    │   └── test_advanced_features.py
    ├── .env.example
    ├── .gitignore
    ├── pytest.ini
    ├── requirements.txt
    └── README.md
```

---

## 3. Windows PowerShell Setup

```powershell
cd "backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend\.env` and configure at least `GEMINI_API_KEY` and `GEMINI_MODEL`.

### Database Setup (PostgreSQL + Alembic)

For PostgreSQL in production:
1. Install a PostgreSQL driver: `pip install "psycopg[binary]"`
2. Set `DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/ai_work_assistant` in `.env`
3. Run migrations:

```powershell
alembic upgrade head
```

For quick local development without PostgreSQL, leave `DATABASE_URL` pointing to SQLite (e.g., `sqlite:///./ai_work_assistant.db`); tables are auto-created on startup. No API keys or credentials are ever stored in the database.

### Start the Server

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

---

## 4. Key Architecture Workflows

### Direct Context Document Analysis (Not RAG)
`POST /api/v1/document/analyze` passes user text directly inside `<UNTRUSTED_DOCUMENT>` delimiters. It enforces `DOCUMENT_MAX_CHARS` and `DOCUMENT_MAX_ESTIMATED_TOKENS` and returns `422` if oversized—it **never silently truncates** content.

### Smart Task Planner — Gemini Function Calling Flow
1. User sends `POST /api/v1/tasks` with `{"instruction": "Add high priority task to finalize budget by 2026-12-30"}`.
2. Backend sends the instruction + typed tool declarations (`create_task`, `list_tasks`, `update_task`, `delete_task`) to Gemini.
3. Gemini emits structured `function_calls` (never raw SQL).
4. Backend validates arguments with Pydantic (`CreateTaskToolArgs`, `UpdateTaskToolArgs`, etc.) and enforces `owner_id` + `API_AUTH_TOKEN` authorization in Python code.
5. Backend executes the validated SQLAlchemy ORM operation.
6. Backend sends `types.Part.from_function_response(...)` back to Gemini.
7. Gemini produces the final user-facing message; response includes `tool_actions` audit entries and affected `tasks`.

### SSE Streaming (`POST /api/v1/chat/stream`)
Streams `text/event-stream` events:
- `event: meta` — selected model, `conversation_id`, summarization status
- `event: delta` — incremental text chunks from `client.aio.models.generate_content_stream`
- `event: done` — final usage, `usage_is_estimated`, and `estimated_cost_usd` (if configured)
- `event: error` — safe error code/message if upstream fails

### Token Counting, Cost Estimation & Conversation Summarization
- **Token Tracking (`core/token_tracker.py`)**: Always prefers provider-reported `usage_metadata`. When unavailable, falls back to a heuristic estimate explicitly tagged with `is_estimated=true`.
- **Cost Estimation (`core/cost_tracker.py`)**: No outdated hardcoded prices. Set `LLM_PRICING_JSON` in `.env`, e.g.:
  ```env
  LLM_PRICING_JSON={"gemini-2.5-flash":{"input_per_1m_usd":0.30,"output_per_1m_usd":2.50}}
  ```
- **Summarization (`core/context_manager.py`)**: When chat history exceeds `CHAT_SUMMARIZE_THRESHOLD_MESSAGES`, older turns are condensed while preserving `CHAT_KEEP_RECENT_MESSAGES` verbatim. Summarization is lossy and clearly noted via `context_note`.

### Guardrails & Security
- Request body size limit (`MAX_REQUEST_BODY_BYTES`, HTTP `413`)
- Sliding-window rate limiting on `/api/` (`RATE_LIMIT_REQUESTS_PER_MINUTE`, HTTP `429`)
- Model allowlist validation (`GEMINI_ALLOWED_MODELS`, HTTP `422`)
- Prompt-injection signal logging + `<UNTRUSTED_*>` delimiter isolation
- Backend-enforced authorization (`API_AUTH_TOKEN` + `X-User-ID` owner isolation on `PATCH`/`DELETE` tasks and modifying tool calls)
- Retry with jittered exponential backoff for transient errors (`429`, `500`, `502`, `503`)
- Secret redaction in logs (`SensitiveDataFilter` + `redact_sensitive_text`)

> Prompt instructions are never treated as a security boundary—all validation, ownership checks, and permissions are enforced in Python backend code.

---

## 5. Postman Examples

### Streaming Chat (`POST /api/v1/chat/stream`)
```json
{
  "message": "Write a 3-bullet launch checklist for a FastAPI service.",
  "model": "gemini-2.5-flash",
  "temperature": 0.5
}
```

### Document Analyzer (`POST /api/v1/document/analyze`)
```json
{
  "operation": "action_items",
  "content": "Meeting notes: Priya will finalize the UI mockups by Wednesday. Arjun will deploy staging on Friday."
}
```

### Decision Assistant (`POST /api/v1/decision/analyze`)
```json
{
  "question": "Which backend framework should we use for our new AI API?",
  "options": ["FastAPI", "Django REST Framework"],
  "criteria": ["async support", "developer speed", "ecosystem"]
}
```

### Smart Task Planner — Natural Language (`POST /api/v1/tasks`)
Headers (if `API_AUTH_TOKEN` is set): `Authorization: Bearer <token>`, `X-User-ID: alice`
```json
{
  "instruction": "Create a high priority task to review the Q4 security audit by 2026-12-28."
}
```

### Smart Task Planner — Direct Create (`POST /api/v1/tasks`)
```json
{
  "title": "Configure PostgreSQL backups",
  "priority": "high",
  "deadline": "2026-12-29"
}
```

### Interview Coach — Generate (`POST /api/v1/interview/generate`)
```json
{
  "technology": "FastAPI",
  "difficulty": "intermediate",
  "num_questions": 3,
  "topic": "dependency injection and async"
}
```

### Interview Coach — Evaluate (`POST /api/v1/interview/evaluate`)
```json
{
  "technology": "Python",
  "difficulty": "intermediate",
  "question": "What are Python generators?",
  "candidate_answer": "Generators use yield to return items lazily without storing the whole sequence in memory."
}
```

### Data Extractor (`POST /api/v1/extraction/parse`)
```json
{
  "text": "Contract with NovaTech Pvt Ltd for $4,500 signed 2026-12-10. Reach ananya@novatech.example or +91-9876543210. Follow up with legal review next week."
}
```

---

## 6. Evaluation Framework

Run deterministic quality, schema-validation, relevance, completeness, and latency evaluations using `evaluation/evaluator.py`:
- `evaluation/test_cases.py` defines deterministic cases across `chat`, `email`, `translation`, `document`, `decision`, `interview`, and `extraction`.
- `LLMEvaluator.compare_models()` ranks multiple models by score, pass rate, and average latency.

---

## 7. Running Tests

All automated tests mock Gemini calls and use an isolated in-memory SQLite database (zero paid API calls or running Postgres required):

```powershell
pytest -v
```

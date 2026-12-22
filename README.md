# CarePilot

**AI healthcare marketing workspace for clinic teams**

CarePilot is a local assessment prototype for planning and reviewing clinic marketing work. It brings together a web workspace, a tenant-scoped API, background AI workflows, a clinic knowledge API, and an approval and audit trail.

CarePilot does not connect to live advertising, social publishing, booking, analytics, or competitor research services. Publishing and spending are simulated. Market assumptions produced without clinic-supplied source material are labeled as synthetic. Use synthetic data for local demonstrations; do not upload patient records.

## What the project currently does

- Provides clinic registration and sign-in, clinic profiles, role-aware workspace screens, a dashboard, and an audit view.
- Runs a persisted marketing workflow with an AI Marketing Director, Market Research, Social Media, SEO and GEO, and Video Production steps.
- Produces a strategy, research artifact, seven-day social calendar with draft posts, search recommendations, and short-form video scripts.
- Streams workflow progress to the browser with server-sent events (SSE), and records workflow tasks, artifacts, provider usage when available, and audit events.
- Requires a reviewer decision before the prototype records a simulated publishing result. Reviewers can approve, reject, or request changes; requested changes start a new workflow revision.
- Supports clinic-scoped knowledge document ingestion and vector search through the backend API. Accepted formats are PDF, DOCX, TXT, Markdown, and CSV, up to 8 MB per file. The current web knowledge screen says document upload is not enabled, so use the API or Postman collection for this backend capability.
- Supports a synthetic simulation provider by default, with optional OpenAI and Gemini model providers when configured.

## Architecture

```mermaid
flowchart LR
  User[Clinic team] --> Web[React and TypeScript frontend]
  Web -->|REST and SSE| API[FastAPI API]
  API --> DB[(MySQL)]
  API --> Queue[Redis and Celery]
  Queue --> Worker[LangGraph workflow worker]
  Worker --> Model[Simulation, OpenAI, or Gemini]
  API --> Vector[(Qdrant knowledge search)]
  Worker --> Vector
  Worker --> DB
```

| Component | Implementation in this repository |
| --- | --- |
| Frontend | React 18, TypeScript, Vite, React Router, TanStack Query, and Zustand |
| API | FastAPI, Pydantic, SQLAlchemy, and JWT bearer authentication |
| Workflow | LangGraph orchestration executed by Celery workers |
| Relational data | MySQL 8.4 in Docker Compose; Alembic migrations are in `backend/alembic/` |
| Queue and worker backend | Redis 7 and Celery |
| Knowledge retrieval | Qdrant vector store with clinic-scoped filters |
| LLM providers | Synthetic simulation, OpenAI, or Gemini, selected by server configuration |
| Containers | Python 3.12, Node 22, and Nginx 1.27 base images |

Dependency ranges are declared in `backend/requirements.txt` and `frontend/package.json`; lock-file versions are in `frontend/package-lock.json`.

## AI workflow

```mermaid
flowchart TD
  Start[Clinic objective] --> Context[Validate clinic and load tenant context]
  Context --> Plan[Marketing Director plan]
  Plan --> Research[Research and source checks]
  Research --> Social[Social calendar and drafts]
  Research --> SEO[SEO and GEO recommendations]
  Research --> Video[Short-form video scripts]
  Social --> Strategy[Consolidate strategy]
  SEO --> Strategy
  Video --> Strategy
  Strategy --> Policy[Policy and provenance checks]
  Policy --> Review[Human approval]
  Review -->|Approve| Sim[Record simulated publishing]
  Review -->|Request changes| Retry[Generate a revised package]
  Retry --> Policy
  Review -->|Reject| Audit[Record rejection in audit history]
  Sim --> Audit
```

The workflow uses structured agent outputs and artifact references. When simulation is selected, generated content is a demonstration result, not evidence of live market activity. Knowledge retrieval can ground output in clinic materials when those materials have been ingested successfully.

## Quick start with Docker

### Prerequisites

- Docker Desktop with Docker Compose available as `docker compose`.
- Git, if you are cloning the repository.

### Start the services

From the repository root in PowerShell:

```powershell
Copy-Item .env.example .env
```

Open `.env` in a local editor. Set unique local values for the database and signing/encryption secrets before starting. Keep model API keys blank if you want to use simulation mode. The `.env` file is ignored by Git; do not commit it.

Then build and start the stack:

```powershell
docker compose up --build -d
docker compose ps
```

The API container applies Alembic migrations at startup. It seeds the synthetic demo clinic only when `SEED_DEMO_DATA` is enabled in the local environment. Leave seeding disabled outside a local demo.

| Service | Local address |
| --- | --- |
| CarePilot web app | [http://localhost](http://localhost) |
| FastAPI Swagger UI | [http://localhost:8000/docs](http://localhost:8000/docs) |
| OpenAPI JSON | [http://localhost:8000/openapi.json](http://localhost:8000/openapi.json) |
| API liveness | [http://localhost:8000/health/live](http://localhost:8000/health/live) |
| API readiness | [http://localhost:8000/health/ready](http://localhost:8000/health/ready) |
| Qdrant HTTP service | [http://localhost:6333](http://localhost:6333) |

Follow service logs with:

```powershell
docker compose logs -f api worker frontend
```

Stop the containers and keep their local named volumes with:

```powershell
docker compose down
```

The named volumes retain MySQL, Redis, and Qdrant data. `docker compose down -v` removes those local volumes and their contents.

## Configuration

Copy the variable names below from `.env.example` and set values in your ignored local `.env`. This README intentionally contains no passwords, tokens, or API key values.

| Purpose | Environment variable names |
| --- | --- |
| MySQL credentials and database | `MYSQL_ROOT_PASSWORD`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`, `DATABASE_URL` |
| Redis and Qdrant | `REDIS_URL`, `QDRANT_URL` |
| Authentication and encryption | `JWT_SECRET_KEY`, `ENCRYPTION_KEY` |
| AI provider | `LLM_PROVIDER`, `LLM_MODEL`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `EMBEDDING_MODEL`, `SIMULATION_MODE` |
| Local demo and browser/API connection | `SEED_DEMO_DATA`, `ALLOWED_ORIGINS`, `VITE_API_URL` |

`LLM_PROVIDER` supports `simulation`, `openai`, and `gemini`. The backend falls back to simulation when a live provider is not configured. Model calls use structured output with temperature `0.3`; provider and model usage are recorded when the provider returns usage metadata. In simulation mode, deterministic local embeddings are used. Live embedding calls use the configured provider. Review `.env.example` and `backend/app/core/config.py` for current defaults and names; set secure values for any shared environment.

## Local development without the frontend container

The backend still needs MySQL, Redis, and Qdrant available. Docker Compose can provide those services while the API and UI run on the host, or you can run the full stack with the Docker instructions above.

For a host-run backend, configure the required settings as shell environment variables or in `backend/.env` with values for services reachable from your computer. The root `.env` is read by Docker Compose and passed into its containers; its Compose service hostnames are not automatically usable by a backend process running directly on your computer.

Backend setup, from the repository root:

```powershell
cd backend
python -m venv .venv
\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

In another PowerShell window, install and start the frontend:

```powershell
cd frontend
npm ci
npm run dev
```

The Vite development server prints its local URL. Configure `VITE_API_URL` and `ALLOWED_ORIGINS` in the local environment if the frontend or API is not using the default local addresses.

## API overview

The API base path is `/api/v1`. Clinic data routes use bearer authentication and are scoped to the signed-in user's clinic membership. The complete request and response schemas are available in Swagger UI while the API is running.

| Area | Routes |
| --- | --- |
| Authentication | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Clinics and dashboard | `POST /clinics`, `GET /clinics`, `GET/PATCH /clinics/{clinic_id}`, `GET /clinics/{clinic_id}/dashboard` |
| Workflows, tasks, artifacts, and SSE events | `POST/GET /workflows`, `GET /workflows/{workflow_id}`, `GET /workflows/{workflow_id}/tasks`, `GET /workflows/{workflow_id}/artifacts`, `GET /workflows/{workflow_id}/events`, `POST /workflows/{workflow_id}/cancel`, `POST /workflows/{workflow_id}/retry` |
| Review and audit | `GET /approvals`, `GET /approvals/{approval_id}`, `POST /approvals/{approval_id}/approve`, `POST /approvals/{approval_id}/reject`, `POST /approvals/{approval_id}/request-changes`, `GET /audit/logs` |
| Knowledge documents and search | `POST/GET /knowledge/documents`, `DELETE /knowledge/documents/{document_id}`, `POST /knowledge/documents/{document_id}/reindex`, `POST /knowledge/search` |
| Agent and provider status | `GET /agents`, `GET /settings/ai-provider`, `GET /analytics/overview` |

The root `postman_collection.json` can be imported into Postman for a guided API flow. `docs/api-documentation.md` describes authentication and collection usage.

## Repository map

```text
backend/
  app/agents/          Agent prompts and structured outputs
  app/core/            Configuration and authentication helpers
  app/llm/             Provider selection and structured model calls
  app/orchestration/   LangGraph workflow, state, and persistence
  app/rag/             Document ingestion, embeddings, and retrieval
  app/workers/         Celery worker and workflow task
  alembic/             Database migrations
  tests/               Backend test suite
frontend/
  src/pages/           Sign-in and workspace pages
  src/services/        API client and notifications
  src/stores/          Client authentication/workspace state
docs/                  Architecture, API, security, deployment, and planning notes
project-docs/          Generated project documentation PDF
docker-compose.yml     Local multi-service development stack
postman_collection.json  API request collection
```

## Tests and useful commands

Run the backend test suite from `backend/`:

```powershell
pytest
```

Build the frontend from `frontend/`:

```powershell
npm ci
npm run build
```

Other useful Compose commands:

```powershell
docker compose config
docker compose restart api worker
docker compose logs -f
```

## Current scope and limitations

- This is an assessment prototype, not a production healthcare service. No certification or legal compliance is claimed.
- Do not use patient records or other sensitive clinical information in the demo.
- Market-research assumptions are synthetic unless clinic source material is supplied; the application does not browse the web for competitors or keyword volumes.
- External publishing, ad spend, booking, analytics, and CRM actions are not connected. Approval records a simulated result only.
- The backend provides knowledge ingestion and search routes, while the current frontend marks document upload as not enabled.
- Production use would require a security and privacy review, real provider and integration decisions, managed secrets, monitored backups, deployment controls, and load testing. See `docs/security.md`, `docs/deployment.md`, and `docs/load-test-plan.md` for the documented direction and gaps.

## Maintainer

Prepared by Repana Vishnu Vardhan.

# Architecture

## Assessment slice

```mermaid
flowchart LR
  UI[React + TypeScript workspace] -->|REST / SSE| API[FastAPI /api/v1]
  API --> AUTH[JWT + tenant context]
  API --> DB[(MySQL 8: clinics, workflows, artifacts, approvals, audit)]
  API --> Q[Redis: Celery jobs and event fanout]
  Q --> W[LangGraph worker]
  W --> LLM[Provider adapter: OpenAI / Gemini / simulation]
  W --> DB
  W --> V[(Qdrant: tenant-filtered knowledge chunks)]
  API --> V
```

The API authenticates users and resolves their active clinic membership before loading tenant-owned records. The workflow stores a typed snapshot and append-only event records in MySQL. LangGraph coordinates a director planning step, research, dependent social/SEO/video work, consolidation, policy checks, and an approval pause. Approvals are tied to an artifact version; changes invalidate approval. Simulated publication is only dispatched after approval.

## Workflow dependency graph

```mermaid
flowchart TD
  A[Validate objective and clinic] --> B[Load clinic context + retrieve knowledge]
  B --> C[Director task plan]
  C --> D[Market research]
  D --> E{Validate research and citations}
  E -->|valid| F[Social content]
  E -->|valid| G[SEO recommendations]
  E -->|valid| H[Video scripts]
  F --> I[Director consolidation]
  G --> I
  H --> I
  I --> J[Safety and source policy]
  J --> K[Persist approval request and pause]
  K -->|approve| L[Simulated publish + audit]
  K -->|changes requested| M[Revision from reviewer feedback]
  M --> J
  K -->|reject| N[Close as rejected + audit]
```

Social, SEO, and video are separate graph branches over shared research artifacts. Outputs carry references to research/knowledge artifacts. A database-backed state snapshot and event log allow clients to reconnect; review resumes using the saved workflow state.

## Production direction

Stateless API replicas, separately scaled queue workers, managed MySQL and Redis, private object storage, Qdrant with tenant-filtered payload constraints, provider rate limits, per-tenant concurrency quotas, centralized logs/metrics/traces, and managed secrets are proposed. See `deployment.md` and `load-test-plan.md`. This prototype has not been load-tested.

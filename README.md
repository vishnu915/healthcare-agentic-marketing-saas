# CarePilot — AI healthcare marketing workspace

CarePilot is an assessment prototype for clinic teams. It demonstrates clinic onboarding, a persisted agent workflow, research-grounded marketing outputs, human approval/revision, simulated publishing, and audit history. The included London Central GP Clinic seed is explicitly synthetic test data.

## Start locally

1. Copy `.env.example` to `.env` and replace the development secrets.
2. Run `docker compose up --build`.
3. Open [http://localhost](http://localhost). The synthetic demo clinic is seeded when `SEED_DEMO_DATA=true`. The API and interactive OpenAPI docs are at [http://localhost:8000/docs](http://localhost:8000/docs).

The default provider is `simulation`, which makes the assessment workflow usable without API credentials. Set `LLM_PROVIDER=openai` and `OPENAI_API_KEY`, or `LLM_PROVIDER=gemini` and `GEMINI_API_KEY`, to use live model generation. Simulation results are labeled and are not external market research. Every external publishing or spending action remains simulated and gated by approval.

## Development

- Backend: `cd backend; pip install -r requirements.txt; uvicorn app.main:app --reload`
- Frontend: `cd frontend; npm install; npm run dev`
- Migrations: `cd backend; alembic upgrade head`
- Seed the synthetic clinic: `cd backend; python -m app.seed`
- Tests: `cd backend; pytest`

Use the in-app synthetic demo option for local evaluation. Keep simulation mode enabled for demos.

For local backend development without Compose, set `DATABASE_URL` to a MySQL 8 URL and run `python -m app.seed` after migrations. MySQL is the transactional source of truth. Redis and Qdrant are included for worker and retrieval services. Set `SEED_DEMO_DATA=false` outside a local assessment environment.

## Assessment demonstration

Register a clinic or choose the seeded synthetic clinic, enter a marketing objective and request a strategy. Watch persisted workflow events arrive over SSE. The workflow creates one 7-day calendar, three social posts, two short-form scripts, three SEO recommendations, and one consolidated strategy. Review the approval request and approve, reject, or request changes. Approval records a simulated publishing result. Then inspect the linked audit history.

## Scope and status

The working vertical slice is assessment-ready, not a production healthcare service. See `docs/assessment-checklist.md` for implemented behavior and limitations. Production deployment requires provider credentials, security/privacy review, clinical marketing review, operational controls, and performance evidence. No production certification or legal compliance is claimed.

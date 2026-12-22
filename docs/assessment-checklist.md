# Assessment checklist and delivery status

## Working assessment vertical slice

- Clinic registration and sign-in with tenant membership and roles.
- Clinic profile, services, and marketing objective persist in MySQL.
- Configurable provider adapter: OpenAI, Gemini, or clearly labeled simulation.
- Director planning, structured research, downstream social/SEO/video agents, and strategy consolidation in a LangGraph workflow.
- Research-grounded outputs: exactly one 7-day calendar, three complete social posts, two short video scripts, three SEO recommendations, and one strategy.
- Workflow status/events/tasks/artifacts endpoints and persisted SSE event stream.
- Approval, rejection, and change-request paths; approved simulated publish with idempotency and audit linkage.
- PDF, DOCX, TXT, Markdown and CSV extraction, chunking, embedding, Qdrant indexing, tenant-filtered semantic search, re-indexing and deletion.
- Dashboard/API integration and a review inbox.

## Prototype limitations

The prototype does not provide a production-ready subscription system, provider OAuth, real publishing/spend, complete clinic administration, or all 20 requested commercial pages. Live integration adapters remain future work. User auth is JWT based but lacks production refresh-token rotation, forgot-password email delivery, MFA, and a security review. The initial graph runs via Celery but task queue isolation and durable graph checkpoints require hardening. UI currently focuses on the requested vertical slice.

## Milestone sequence

1. Foundation, containers, persistence, health, docs.
2. Authentication, memberships, roles, tenant scoping.
3. Clinic onboarding and dashboard.
4. Provider abstraction, RAG ingestion and retrieval.
5. LangGraph director and specialist agents.
6. Real-time workflow visualization.
7. Content editing and approval.
8. Audit and simulated integrations.
9. Remaining specialist workspaces.
10. Analytics, subscriptions and limits.
11. Security review, evaluation, load testing, deployment hardening.

## Architecture assumptions and risks

- Demonstration records are synthetic and must remain free of patient-identifiable data.
- Live provider calls can incur costs and may transmit clinic business information; opt-in configuration, data-processing review, redaction, and contractual review are needed before use.
- Simulated market insights are synthetic, not competitor research or real search-volume claims.
- Healthcare marketing content requires qualified human review. Clinical questions must be escalated.
- UK GDPR, PECR, professional standards and healthcare advertising obligations need specialist review; this prototype does not claim compliance.
- A £50,000 initial build budget is an planning assumption only: discovery/design £6k, product/backend £18k, AI/data £9k, frontend £10k, security/QA £5k, deployment/docs £2k.
- Monthly operating costs depend on usage, provider pricing, retention, and cloud sizing. Use the estimator in `cost-estimation.md`; figures are configurable estimates, not quotes.

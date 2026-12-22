# Database design

MySQL 8 is the transactional source of truth. Tenant-owned rows have a clinic ID; queries resolve clinic membership from the authenticated user, and foreign keys tie tenant records back to their clinic. UUIDs are stored as 36-character strings in this prototype. Times are UTC. Currency uses Decimal. JSON columns hold versioned structured agent state and provider metadata. Alembic owns schema changes.

```mermaid
erDiagram
  clinics ||--o{ memberships : has
  users ||--o{ memberships : joins
  clinics ||--o{ workflows : owns
  workflows ||--o{ artifacts : produces
  workflows ||--o{ approvals : requests
  workflows ||--o{ workflow_events : records
  clinics ||--o{ audit_logs : scopes
  clinics ||--o{ campaigns : plans
```

Core tables: users, clinics, memberships, campaigns, workflows, workflow_artifacts, approvals, workflow_events, and audit_logs. Extend with documents/chunks, integrations, notifications, usage records, and idempotency keys before commercial deployment. Tenant isolation must be exercised in automated security tests and reviewed alongside all new repository methods.

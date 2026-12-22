# API documentation

FastAPI publishes OpenAPI JSON at `/openapi.json` and Swagger UI at `/docs` when the API is running. All clinic data routes require a Bearer access token. The token is scoped to the user's clinic membership; cross-tenant IDs return 404. Owner and marketing manager roles can initiate workflows. Owner, manager, and content reviewer roles can decide approval requests. Viewer can read.

## Postman collection

Import `postman_collection.json` from the repository root. The collection has register/login, dashboard, workflow start, SSE, artifact review, approval/reject/change request, and audit requests. Store the returned `access_token`, `clinic_id`, and `workflow_id` as collection variables.

# Deployment

The included Compose stack provides MySQL 8, Redis, Qdrant, FastAPI API/worker, and the frontend behind Nginx. For AWS, use an ALB, ECS/Fargate services for API and workers, RDS MySQL Multi-AZ, ElastiCache Redis, private S3 with KMS for documents, Secrets Manager, CloudWatch/OpenTelemetry collector, WAF, and private networking. Use per-environment accounts, immutable images, migration jobs, backups, restore drills, and staged rollouts. No paid infrastructure has been provisioned.

Before deployment: rotate example credentials, use TLS, constrain CORS, set strong JWT and encryption secrets, add egress controls, configure backups and retention, review provider data flows, run security/evaluation/load tests, and complete legal/clinical governance review.

# C. Production-ready architecture and deployment

Audit against the official AI Discovery brief, 18 December 2026. The active competition deployment is a single EC2 instance in Mumbai serving the full-page app and widget over HTTPS, with OpenAI, Pinecone and a pinned local snapshot. Harshal reported successful systemd startup, health and certificate renewal dry-run. A public three-user HTTPS smoke completed on 18 December. See [evaluation results](../../eval/RESULTS_2026-12-18.md).

| Requirement | Status | Existing evidence and remaining work |
| --- | --- | --- |
| Production cloud architecture | Partial | EC2, Nginx, FastAPI, SQLite and private S3 snapshot archive. Bank production review and hardened architecture remain. |
| Horizontal scaling and load balancing | Planned | One Uvicorn service. Move stateless APIs to multiple ECS tasks behind ALB, share durable session storage and snapshot version. |
| Concurrent multi-user handling | Demonstrated at small scale | 3/3 concurrent HTTPS requests completed. Establish sustained traffic capacity and isolation, test throttling and recovery. |
| Queue or pub/sub | Planned | Operator crawl/publish commands exist. EventBridge and SQS with retry/DLQ are proposed for refresh jobs. |
| Caching and optimisation | Partial | Pinned in-memory source snapshot, lazy widget, bounded retrieval. Measure latency, then add version-aware public-answer caching with appropriate privacy controls. |
| Rate limits, timeouts, retries and failure | Partial | Nginx per-IP/global limits, Uvicorn concurrency cap, provider timeout, crawler retry, safe refusal. Test overload, provider outages and retry behavior end to end. |
| Monitoring, logging, alerting and dashboards | Partial | systemd status and sanitized diagnostics. Confirm EC2 CloudWatch metrics/alarms, add dashboards and request-level latency/error/provider metrics without raw questions. |
| Content refresh and index updates | Partial | Sitemap crawl, report, stable IDs, upserts/deletes, snapshot publication metadata and SHA-256 S3 checks. Schedule approved daily refresh, implement admin review, alert on staleness and test version rollback. |
| Cost monitoring and cost per interaction | Partial | Runbook estimates AWS and model costs. Collect actual usage and budget alerts, compute cost per completed and failed interaction. |
| High availability and disaster recovery | Partial | S3 source archive, systemd restart and backup procedure. Test restore, add multi-AZ replicas and shared session storage. |
| Development, test and production separation | Partial | Local fixtures and live EC2 with separate configuration. Add isolated cloud environments, release automation and CI/CD gates. |
| Secure credentials and configuration | Partial | Local ignored settings, protected server env file, HTTPS and scoped filesystem service. Confirm IAM permissions, rotation and managed secrets for production. |
| Injection, jailbreak, leakage and abuse | Partial | Masking, bounded requests, evidence checks, refusal and adversarial fixture tests. Formal threat model and structured live red-team report remain. |
| PII and sensitive financial data | Partial | Masking, browser-owned sessions, limited retention, no bank-account API. Validate redaction coverage, privacy policy, deletion and retention under bank requirements. |

The current instance is a working public competition prototype. The design for a scaled production service is in [AWS deployment](../AWS_DEPLOYMENT.md). Production readiness depends on completing the remaining controls and measuring operational behavior.

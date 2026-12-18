# 7. Expected deliverables

Submission inventory against the official AI Discovery brief, 18 December 2026.

| Deliverable | Status | Evidence or remaining work |
| --- | --- | --- |
| Working prototype accessible in demo environment | Delivered | [Full-page](https://13.127.175.156/) and [widget](https://13.127.175.156/widget/), live health and concurrent smoke. |
| Source with setup/deployment instructions | Delivered | [README](../../README.md), [AWS deployment](../AWS_DEPLOYMENT.md), [live updates](../LIVE_UPDATES.md). Submit repository link and release identifier. |
| Embeddable widget, SDK, npm or equivalent | Delivered | [Web component and integration instructions](../../widget/README.md). Approved host validation remains. |
| Architecture and data-flow diagrams | Delivered | [README](../../README.md) and cloud diagram in [deployment runbook](../AWS_DEPLOYMENT.md). |
| Technology stack | Delivered | [README technology table](../../README.md#technology). |
| Content ingestion and refresh | Partial | Crawl, report, publish, S3 snapshot and index sync exist. Automatic refresh and operational admin review remain. |
| API and integration documentation | Delivered | [OpenAPI](../../contracts/openapi.yaml), [widget README](../../widget/README.md). Live contract conformance and bank integration review remain. |
| Evaluation dataset and method | Delivered | [50-question development set](../Test_docs/AUTTAR_MANUAL_EVAL_50.csv), [method](../Test_docs/MANUAL_EVAL_METHOD.md). Independent sealed evaluation remains. |
| Detailed accuracy, safety, latency, scalability and cost results | Partial | [Measured report](../../eval/RESULTS_2026-12-18.md), estimated cost in deployment runbook. Complete scored quality, safety, sustained load and actual cost evaluation. |
| Load and concurrency results | Partial | 3/3 concurrent live smoke. Run sustained and incremental load under agreed limits. |
| Threat model and adversarial report | Partial | Guardrails, adversarial questions and tests exist. Formal threat model and scored red-team report remain. |
| Monitoring and operations | Partial | systemd/Nginx, operator runbook and recovery procedure. Cloud alarms and dashboards require confirmation. |
| Known limitations and improvements | Delivered | [Production](PRODUCTION_READINESS.md), [functional](MINIMUM_FUNCTIONAL_EXPECTATIONS.md) and [integration](INTEGRATION.md) audits. |
| Recorded demonstration | Pending verification | Record the live app, citations, multilingual questions, follow-ups, voice and safe refusal; attach actual recording to submission. |
| Final presentation and live demonstration | Partial | Live prototype available; final presentation and jury demonstration still need completion/confirmation. |

Keep the submission reproducible with the release hash, demo URL and approved snapshot ID. Credential handover must use the competition's authorized secure channel.

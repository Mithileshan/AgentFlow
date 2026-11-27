# Architecture decisions

Status: proposed decisions. Revisit at the named checkpoints.

| Decision | Rationale | Trade-off |
|---|---|---|
| Ordered execution with typed references | Makes dependent results and verification predictable | Parallel independent steps can improve latency but complicate retries and tracing |
| Registry as the execution boundary | Centralizes schemas, idempotency and approval | New tools need explicit contracts and registration |
| In-process state then SQLite | Keeps AF-01 focused on a working slice and AF-02 on recovery | External queue or database may be needed for scale |
| Model adapter with structured output | Supports live providers while tests use fixtures | A provider capability check is needed before making live claims |
| Separate planning and synthesis from orchestration | Model output remains data and policy executes under trusted control | Adds validation and separate provider calls |

Open decisions: select the live model and approved external connector based on availability, licensing and cost. Validate SQLite recovery under concurrent requests before deciding whether a queue is warranted. Set production authentication and retention based on the deployment target in AF-05.

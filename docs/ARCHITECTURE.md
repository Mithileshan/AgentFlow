# Architecture

The CLI, durable runner, approvals, and local API are implemented. Local tests verify the main execution and recovery paths. Deployment and full evaluation remain planned.

```mermaid
flowchart LR
  CLI[CLI] --> ORCH[Orchestrator]
  API[HTTP API] --> ORCH
  ORCH --> PLAN[Structured planner]
  PLAN --> LLM[LLM provider]
  ORCH --> POLICY[Authorization and validation]
  POLICY --> REG[Tool registry]
  REG --> TOOLS[Approved tool handlers]
  ORCH --> STORE[Run state and trace]
  ORCH --> RESP[Result synthesis]
  RESP --> LLM
```

- Entry points validate requests and hand off to a single orchestrator. CLI supports the first vertical slice. The standard-library API reuses the core planner, task validation and tool registry.
- The planner converts a request into a dependency-ordered list. It can reference outputs from earlier steps. The orchestrator verifies all references and executes steps serially with one shared step and retry budget.
- The registry maps registered identifiers to typed handlers. Start with calculation, fixture-catalog lookup, and tabular aggregation. Additional integrations use explicitly configured destinations and capabilities.
- The executor delegates input validation and permission evaluation to policy code before dispatch. It validates output before recording it. The model receives labeled tool data; only the orchestrator can dispatch tools.
- The CLI uses in-process state. The API uses a SQLite run journal with owner scope, checkpoints and structured events. A transaction commits each step outcome together with its checkpoint; expiring worker leases prevent competing workers from committing to the same run. Use one API replica with SQLite.
- The final synthesizer receives successful outputs and typed failure summaries. It can report partial completion without claiming execution success for failed steps.
- Treat user text and tool responses as untrusted. Execution settings, authorization, secrets, and approval state come from trusted configuration and session context. Do not log credentials or raw prompts by default.
- A single optional external tool can read the Nager.Date holiday listing after the run owner approves the exact tool and arguments. Local tools stay available without network access.
- The deployment target is a Docker container with an unprivileged process, a mounted state volume, configuration from environment variables, and CI that verifies offline tests.

## Design decisions

Status: proposed decisions. Revisit at the named checkpoints.

| Decision | Rationale | Trade-off |
|---|---|---|
| Ordered execution with typed references | Makes dependent results and verification predictable | Parallel independent steps can improve latency but complicate retries and tracing |
| Registry as the execution boundary | Centralizes schemas, idempotency and approval | New tools need explicit contracts and registration |
| In-process state then SQLite | Keeps AF-01 focused on a working slice and AF-02 on recovery | External queue or database may be needed for scale |
| Model adapter with structured output | Supports live providers while tests use fixtures | A provider capability check is needed before making live claims |
| Separate planning and synthesis from orchestration | Model output remains data and policy executes under trusted control | Adds validation and separate provider calls |

Open decisions: select the live model and approved external connector based on availability, licensing and cost. Validate SQLite recovery under concurrent requests before deciding whether a queue is warranted. Set production authentication and retention based on the deployment target in AF-05.

## System flow

Status: proposed. These flows await implementation and verification.

```mermaid
sequenceDiagram
  actor User
  participant Entry as CLI or API
  participant Runner as Orchestrator
  participant Model as Model adapter
  participant Policy as Tool policy
  participant Tool as Tool handler
  participant Store as Run journal
  User->>Entry: Submit task request
  Entry->>Runner: Validated request
  Runner->>Model: Request structured plan
  Model-->>Runner: Proposed steps
  Runner->>Store: Record run and accepted plan
  loop Within global execution budget
    Runner->>Policy: Resolve and authorize step
    Policy-->>Runner: Permit, deny, or await approval
    opt Permitted step
      Runner->>Tool: Validated input
      Tool-->>Runner: Structured result or typed error
    end
    Runner->>Store: Commit outcome and state
  end
  Runner->>Model: Summarize recorded outcomes
  Runner-->>Entry: Result and run ID
  Entry-->>User: Consolidated result
```

```mermaid
flowchart TD
  A[Request text] --> B[Validate and bound input]
  B --> C[Structured plan]
  C --> D[Resolve prior step references]
  D --> E[Validate tool arguments]
  E --> F[Invoke registered tool]
  F --> G[Validate and redact result]
  G --> H[Persist event and checkpoint]
  H --> I[Compose final response]
```

Reject invalid plans, unknown tool IDs and forward references before dispatch. Retry transient failures only for idempotent steps with budget remaining. Pause for trusted approval when required; denial ends the step. On restart, recover recorded completed steps. Ambiguous in-flight side effects require operator resolution before resuming. A malformed final synthesis falls back to a deterministic summary of recorded step outcomes.

## Technology stack

Status: proposed. Runtime choices await verification.

| Layer | Choice | Trade-off |
|---|---|---|
| Runtime | Python 3.10+, per-repo venv | Verified locally with Python 3.10 |
| Contracts | Standard-library dataclasses and strict JSON checks | Validation stays explicit with zero runtime dependencies |
| Model adapter | Fixed-endpoint Gemini adapter and a scripted provider for tests | Provider behavior stays outside the engine, and offline tests use no quota |
| HTTP | Standard-library local HTTP service | Keeps the default environment offline-installable; use trusted TLS termination for remote exposure |
| State | In-memory first, SQLite for durable single-node runs | Simple local setup; single-writer capacity |
| Verification | unittest, loopback HTTP tests, deterministic fixtures | Live provider runs need credentials and quota |
| Delivery | Docker and GitHub Actions | Reproducible packaging and offline CI |

Configuration uses process-level `GEMINI_API_KEY`, optional `AGENTFLOW_GEMINI_MODEL`, and service-only `AGENTFLOW_API_TOKENS`. The service CLI controls the database path, host, port, and optional holiday connector. Plans contain at most ten steps. Documented engine limits keep retries and I/O bounded.

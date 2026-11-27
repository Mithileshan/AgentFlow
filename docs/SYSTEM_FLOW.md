# System flow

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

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

# Architecture

Status: proposed. Phase 0 documentation is present on the remote. Runtime behavior has yet to be verified.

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

- Entry points validate requests and hand off to a single orchestrator. CLI supports the first vertical slice. The proposed FastAPI integration uses the same services and schemas.
- The planner converts a request into a dependency-ordered list. It can reference outputs from earlier steps. The orchestrator verifies all references and executes steps serially with one shared step and retry budget.
- The registry maps registered identifiers to typed handlers. Start with calculation, fixture-catalog lookup, and tabular aggregation. Additional integrations use explicitly configured destinations and capabilities.
- The executor delegates input validation and permission evaluation to policy code before dispatch. It validates output before recording it. The model receives labeled tool data; only the orchestrator can dispatch tools.
- Keep in-process state during the CLI milestone. Add a SQLite run journal for recovery, storing status, checkpoints and redacted trace events. A single writer transaction commits each step outcome and checkpoint together. Use one API replica while SQLite is the local store.
- The final synthesizer receives successful outputs and typed failure summaries. It can report partial completion without claiming execution success for failed steps.
- Treat user text and tool responses as untrusted. Execution settings, authorization, secrets, and approval state come from trusted configuration and session context. Do not log credentials or raw prompts by default.
- Deployment target is a Docker container with an unprivileged process, a mounted state volume, configuration from environment variables, and CI that verifies offline tests.

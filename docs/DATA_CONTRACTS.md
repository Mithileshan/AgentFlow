# Data contracts

Status: proposed. Schemas and persistence behavior await verification.

| Record | Proposed fields and invariants |
|---|---|
| TaskRequest | `request: str` trimmed, nonempty and length-bounded |
| Plan | `steps: list[Step]` ordered and bounded; unique step IDs |
| Step | `id`, `tool`, `arguments`; references use a typed step-and-field object targeting earlier outputs |
| ToolSpec | `id`, input/output schema, permission class, idempotency, timeout, handler |
| StepResult | `step_id`, `status`, validated `output` or structured `error`; attempt count and duration |
| Run | `id`, `status`, plan, step results, start/finish timestamps, model usage if supplied, final answer |
| TraceEvent | `run_id`, monotonic sequence, timestamp, kind, step ID if applicable, outcome, redacted metadata |
| Approval | Run ID, step ID, canonical argument digest, principal, expiry, decision; single-use |

Run statuses are pending, running, awaiting approval, succeeded, partial, failed, and cancelled. SQLite stores runs, checkpoints and append-only trace entries. Key events by run ID and sequence. Persist the step outcome and corresponding trace atomically. Store UTC timestamps; measure durations with a monotonic clock. Set retention for persisted input/output and keep raw prompts out of logs. Treat unavailable model token usage as missing data.

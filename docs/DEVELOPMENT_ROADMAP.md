# Development roadmap

Status: planned. Percentages are cumulative estimates of scope.

| Epic | Estimated scope | Dependency | Demonstration |
|---|---|---|---|
| AF-01 Core | 60% | TicketTriage completion gate | CLI performs a real multi-tool task and records a trace |
| AF-02 Reliability | 75% | AF-01 | Bounded recovery across transient failure and restart |
| AF-03 Integration | 85% | AF-02 | API run shows authorized connector calls and redacted trace |
| AF-04 Evaluation | 95% | AF-03 | Reproducible evaluation with errors and boundary probes |
| AF-05 Delivery | 100% | AF-04 | Container demo and passing CI |

```text
AgentFlow/
  AGENTS.md
  README.md
  docs/
  src/agentflow/
    cli.py
    contracts.py
    planner.py
    runner.py
    policy.py
    state.py
    tools/
    api.py
  tests/
  evaluation/
  pyproject.toml
  .env.example
  Dockerfile
  .github/workflows/
```

A local per-project virtual environment, credentials and runtime state stay outside tracked files.

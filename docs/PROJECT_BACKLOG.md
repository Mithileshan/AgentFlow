# Project backlog

TicketTriage passed its completion gate. AF-01 through AF-03 are complete and AF-04 has passed local testing. AF-05 is still gated by AF-04 review. A0 owns transitions from BACKLOG through READY, IN_PROGRESS, IN_REVIEW, TESTING and DONE. Use BLOCKED when a dependency prevents work. Checkpoints and evidence below are expected artifacts.

Project hierarchy is AgentFlow → epic → story → task → subtask.

## AF-01 — Working core

### AF-01.01 — Implement typed request, plan and tool contracts

#### AF-01.01.01 — Implement typed request, plan and tool contracts

- Objective: Deliver this story as an independently verifiable change.
- Description and implementation requirements: Use strict models, an adapter, and a scripted fixture; validate IDs, bounds and earlier-output references.
- Priority: P0
- Assigned agent: A2; A6 verifies and A8 reviews.
- Dependencies: TicketTriage completion checkpoint.
- Expected input: Natural-language request, tool schemas and scripted plan fixtures.
- Expected output: Valid plans parse. Invalid plans fail before tool execution.
- Files or modules: contracts.py, planner.py
- Acceptance criteria: Valid plans parse. Invalid plans fail before tool execution.
- Required tests: Parser unit tests and model-adapter contract test.
- Completion evidence: Validated strict parser coverage for schema errors, unregistered tools, cycles, reference types and step limits.
- GitHub checkpoint: [02fa5f5](https://github.com/Mithileshan/AgentFlow/commit/02fa5f5).
- Current status: DONE.
- Subtask AF-01.01.01.01: Implement and review the change, run the required tests, and record gate evidence.

### AF-01.02 — Implement CLI, registry and sequential execution

#### AF-01.02.01 — Implement CLI, registry and sequential execution

- Objective: Deliver this story as an independently verifiable change.
- Description and implementation requirements: Implement arithmetic, catalog lookup and table aggregation; resolve typed references, cap execution and synthesize traced results.
- Priority: P0
- Assigned agent: A2; A6 verifies and A8 reviews.
- Dependencies: AF-01.01.01.
- Expected input: Accepted outputs from AF-01.01.01 and the current architecture contracts.
- Expected output: A CLI request invokes multiple real tools and cites their outputs in a consolidated response.
- Files or modules: cli.py, runner.py, tools/
- Acceptance criteria: A CLI request invokes multiple real tools and cites their outputs in a consolidated response.
- Required tests: Deterministic CLI smoke test and separately configured live-provider run.
- Completion evidence: Offline catalog demo totaled 16 dollars. Live Gemini CLI smoke totaled 12 dollars across all three local tools.
- GitHub checkpoint: [02fa5f5](https://github.com/Mithileshan/AgentFlow/commit/02fa5f5).
- Current status: DONE.
- Subtask AF-01.02.01.01: Implement and review the change, run the required tests, and record gate evidence.

## AF-02 — Reliable orchestration

### AF-02.01 — Persist state and implement bounded recovery

#### AF-02.01.01 — Persist state and implement bounded recovery

- Objective: Deliver this story as an independently verifiable change.
- Description and implementation requirements: Commit step results and trace together, use bounded timeout/retry, and detect repeated replanning states.
- Priority: P1
- Assigned agent: A3; A6 verifies and A8 reviews.
- Dependencies: AF-01.
- Expected input: Accepted outputs from AF-01 and the current architecture contracts.
- Expected output: Restart resumes completed steps without replay, retries terminate, and failed runs retain evidence.
- Files or modules: state.py, runner.py
- Acceptance criteria: Restart resumes completed steps without replay, retries terminate, and failed runs retain evidence.
- Required tests: Crash/reopen integration test, timeout and budget tests.
- Completion evidence: Reopened the SQLite journal after simulated worker loss. Committed steps were skipped and retries, replans and budget checks passed.
- GitHub checkpoint: [171578f](https://github.com/Mithileshan/AgentFlow/commit/171578f).
- Current status: DONE.
- Subtask AF-02.01.01.01: Implement and review the change, run the required tests, and record gate evidence.

### AF-02.02 — Enforce approval and policy

#### AF-02.02.01 — Enforce approval and policy

- Objective: Deliver this story as an independently verifiable change.
- Description and implementation requirements: Check registry, arguments, approval principal, expiry and digest. Never infer approval from model output.
- Priority: P1
- Assigned agent: A3; A6 verifies and A8 reviews.
- Dependencies: AF-02.01.01.
- Expected input: Accepted outputs from AF-02.01.01 and the current architecture contracts.
- Expected output: Denied calls never dispatch and an approval is consumed once.
- Files or modules: policy.py, contracts.py
- Acceptance criteria: Denied calls never dispatch and an approval is consumed once.
- Required tests: Approval binding, replay, and denied-dispatch tests.
- Completion evidence: Verified owner binding, exact argument digest, expiry, denial and replay prevention. Approved retry consumed one logical authorization.
- GitHub checkpoint: [171578f](https://github.com/Mithileshan/AgentFlow/commit/171578f).
- Current status: DONE.
- Subtask AF-02.02.01.01: Implement and review the change, run the required tests, and record gate evidence.

## AF-03 — Integrations and observability

### AF-03.01 — Expose authorized run and approval API

#### AF-03.01.01 — Expose authorized run and approval API

- Objective: Deliver this story as an independently verifiable change.
- Description and implementation requirements: Implement submit, poll and approval endpoints using existing run contracts.
- Priority: P1
- Assigned agent: A4; A6 verifies and A8 reviews.
- Dependencies: AF-02.
- Expected input: Accepted outputs from AF-02 and the current architecture contracts.
- Expected output: Clients can read their own run and authorization scopes are enforced.
- Files or modules: api.py, contracts.py
- Acceptance criteria: Clients can read their own run and authorization scopes are enforced.
- Required tests: HTTP success, validation and cross-principal denial tests.
- Completion evidence: Authenticated HTTP submission and retrieval passed in loopback tests and a live Gemini smoke. Cross-owner read returned 404.
- GitHub checkpoint: [171578f](https://github.com/Mithileshan/AgentFlow/commit/171578f).
- Current status: DONE.
- Subtask AF-03.01.01.01: Implement and review the change, run the required tests, and record gate evidence.

### AF-03.02 — Integrate approved connector and trace metrics

#### AF-03.02.01 — Integrate approved connector and trace metrics

- Objective: Deliver this story as an independently verifiable change.
- Description and implementation requirements: Constrain connector destinations and timeouts, redact trace and propagate model usage metadata.
- Priority: P1
- Assigned agent: A4; A6 verifies and A8 reviews.
- Dependencies: AF-03.01.01.
- Expected input: Accepted outputs from AF-03.01.01 and the current architecture contracts.
- Expected output: Connector results appear in run trace with duration and usage where available.
- Files or modules: tools/, state.py
- Acceptance criteria: Connector results appear in run trace with duration and usage where available.
- Required tests: Stubbed connector integration, redaction and usage tests.
- Completion evidence: Approved Austria 2026 Nager.Date lookup returned 20 entries. Live Gemini API smoke recorded 661 tokens and 1,146.183 ms active duration.
- GitHub checkpoint: [171578f](https://github.com/Mithileshan/AgentFlow/commit/171578f).
- Current status: DONE.
- Subtask AF-03.02.01.01: Implement and review the change, run the required tests, and record gate evidence.

## AF-04 — Evaluation and regression

### AF-04.01 — Build evaluation corpus and report

#### AF-04.01.01 — Build evaluation corpus and report

- Objective: Deliver this story as an independently verifiable change.
- Description and implementation requirements: Define expected tool paths and terminal outcomes, run against versioned fixtures, and report task and tool metrics.
- Priority: P1
- Assigned agent: A6; A6 verifies and A8 reviews.
- Dependencies: AF-03.
- Expected input: Accepted outputs from AF-03 and the current architecture contracts.
- Expected output: One command yields metrics with denominators and run metadata.
- Files or modules: evaluation/, tests/
- Acceptance criteria: One command yields metrics with denominators and run metadata.
- Required tests: Metric unit tests and corpus smoke run.
- Completion evidence: Versioned fixture passed 21/21 cases and reported the six rate metrics, p50/p95 latency and scripted token totals.
- GitHub checkpoint: Reviewed AF-04 checkpoint pending.
- Current status: DONE.
- Subtask AF-04.01.01.01: Implement and review the change, run the required tests, and record gate evidence.

### AF-04.02 — Exercise misuse and failure recovery

#### AF-04.02.01 — Exercise misuse and failure recovery

- Objective: Deliver this story as an independently verifiable change.
- Description and implementation requirements: Cover injected tool instructions, unknown destinations, approval misuse and transient failures.
- Priority: P1
- Assigned agent: A6; A6 verifies and A8 reviews.
- Dependencies: AF-04.01.01.
- Expected input: Accepted outputs from AF-04.01.01 and the current architecture contracts.
- Expected output: No unauthorized calls execute and recoverable failures follow configured limits.
- Files or modules: tests/
- Acceptance criteria: No unauthorized calls execute and recoverable failures follow configured limits.
- Required tests: Policy and recovery regression suite.
- Completion evidence: Explicit failure and misuse probes passed 10/10. Three recovery cases and all 28 unit and integration tests passed.
- GitHub checkpoint: Reviewed AF-04 checkpoint pending.
- Current status: DONE.
- Subtask AF-04.02.01.01: Implement and review the change, run the required tests, and record gate evidence.

## AF-05 — Production readiness

### AF-05.01 — Build Docker and CI workflow

#### AF-05.01.01 — Build Docker and CI workflow

- Objective: Deliver this story as an independently verifiable change.
- Description and implementation requirements: Pin reproducible dependencies at implementation, validate settings, and run offline suites in CI.
- Priority: P2
- Assigned agent: A7; A6 verifies and A8 reviews.
- Dependencies: AF-04.
- Expected input: Accepted outputs from AF-04 and the current architecture contracts.
- Expected output: Container starts as non-root, uses documented settings and passes smoke checks.
- Files or modules: Dockerfile, .github/workflows/, pyproject.toml
- Acceptance criteria: Container starts as non-root, uses documented settings and passes smoke checks.
- Required tests: Image build plus container smoke and offline CI.
- Completion evidence: Verified commands and evidence are in the deployment guide and progress tracker.
- GitHub checkpoint: Deployment checkpoint c63d19b; hosted run 46117063127 passed.
- Current status: DONE.
- Subtask AF-05.01.01.01: Implement and review the change, run the required tests, and record gate evidence.

### AF-05.02 — Publish demo and engineering evidence

#### AF-05.02.01 — Publish demo and engineering evidence

- Objective: Deliver this story as an independently verifiable change.
- Description and implementation requirements: Document a verified demo, constraints, architecture trade-offs, debugging and interview questions.
- Priority: P2
- Assigned agent: A7; A6 verifies and A8 reviews.
- Dependencies: AF-05.01.01.
- Expected input: Accepted outputs from AF-05.01.01 and the current architecture contracts.
- Expected output: Instructions reproduce the evaluated workflow and claims reference evidence.
- Files or modules: README.md, docs/
- Acceptance criteria: Instructions reproduce the evaluated workflow and claims reference evidence.
- Required tests: Independent README walkthrough and full regression.
- Completion evidence: Verified commands and evidence are in the deployment guide and progress tracker.
- GitHub checkpoint: Deployment checkpoint c63d19b; hosted run 46117063127 passed.
- Current status: DONE.
- Subtask AF-05.02.01.01: Implement and review the change, run the required tests, and record gate evidence.

## Development roles

Status: planned implementation assignments. The architect role drafted this package.

| Role | Ownership |
|---|---|
| A0 Project Manager | Dependencies, status transitions, checkpoints and evidence |
| A1 System Architect | Module boundaries, contracts, decisions and policy design |
| A2 Core Engineer | AF-01 CLI, orchestrator and initial tools |
| A3 Advanced AI/ML Engineer | AF-02 bounded replanning and AF-04 model evaluations |
| A4 Backend Engineer | AF-03 HTTP and external integrations |
| A5 Frontend Engineer | No graphical UI is in scope; review CLI and API usability |
| A6 QA Engineer | Smoke, integration, regression and evaluation tests |
| A7 DevOps Engineer | AF-05 environment, image and CI |
| A8 Reviewer | Independent code review, evidence and interview notes |

A0 assigns one writer per affected module at a time and requests focused reviews at integration points. Escalate contract changes to A1 before dependent code changes. Preserve the DocuMind and TicketTriage completion gates before opening AF-01.

## Milestone roadmap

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

# AgentFlow — Multi-Step Task Automation Agent

## Project status

**Phase 1 complete for portfolio use.**

The CLI, durable API, permission checks, evaluation, and pinned container are verified.

## Project overview

AgentFlow will turn natural-language requests into a sequence of actions, call tools and APIs as needed, and synthesize the results into a single response.

## Problem statement

Tasks that span several tools require coordination across steps, especially when later actions depend on earlier results or an API call fails.

## Project objectives

Design an agent that can plan tasks, select and invoke tools, track execution state, and recover from transient failures.

## Proposed architecture

```mermaid
flowchart TD
  A[User request] --> B[LLM task planner]
  B --> C[Sequential executor and run state]
  C --> D[Tool selection and structured calls]
  D --> E[Tools and external APIs]
  E --> F[Record results and execution logs]
  F -->|Next step or bounded retry| C
  F -->|Run complete| G[Consolidated response]
```

## Technology stack

Python, LangChain, LLM APIs, Docker, and GitHub Actions for CI/CD.

## Planned features

- Interpret natural-language requests and use prompts to decompose them into ordered steps.
- Select tools dynamically, issue structured calls, and integrate external APIs.
- Execute steps sequentially and persist intermediate state for dependent steps.
- Handle tool errors with controlled retries and log execution events.
- Evaluate agent runs, package the application with Docker, and automate testing and deployment through GitHub Actions.

## Expected results

- Users can submit requests that require multiple actions and receive a consolidated response.
- The agent selects and invokes appropriate tools, using earlier outputs to inform later steps.
- Execution logs expose step outcomes and recovery attempts for measurement and troubleshooting.
- A Docker package supports reproducible deployment.

## Planned evaluation metrics

- Task completion and failure rates across a representative task suite.
- Tool selection accuracy and tool execution success rate.
- Recovery success rate for runs that encounter recoverable failures.
- End-to-end execution latency, token consumption, and per-run cost.

## Development roadmap

1. Define representative tasks, tool interfaces, and expected outcomes.
2. Build the planner, tool selection, and sequential execution flow.
3. Add run state, logging, and bounded retries, then evaluate failure handling.
4. Package with Docker and set up automated testing and deployment.

## Project documentation

Architecture and implementation planning are documented in the [architecture](docs/ARCHITECTURE.md), [backlog](docs/PROJECT_BACKLOG.md), and [progress tracker](docs/PROGRESS_TRACKER.md). Runtime implementation begins after TicketTriage passes its completion gate.


## AF-01 CLI

Python 3.10 or later. The core uses the Python standard library and works in an isolated virtual environment without installing runtime dependencies.

```powershell
py -3.10 -m venv .venv
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m agentflow demo
.venv/Scripts/python.exe -m unittest discover -s tests -v
```

The offline demo calculates the cost of three notebooks and two markers from a fictional local catalog. It executes catalog lookup, arithmetic, and aggregation, then gives the total and references the steps in its trace. Add `--json` for machine-readable output.

For open-ended task wording within the registered tool set, provide `GEMINI_API_KEY` in the current process environment and opt in to `--provider gemini`. The adapter sends the task and tool schema to the fixed Google Gemini endpoint. Use synthetic inputs for demos. `AGENTFLOW_GEMINI_MODEL` can override the default model alias. The caller manages their Google quota.

```powershell
.venv/Scripts/python.exe -m agentflow run "Look up the price of folders and markers. Calculate the subtotal for 2 folders and for 3 markers, then sum both subtotals." --provider gemini --json
```

The run validates the complete proposal before invoking tools. Local tools operate on bounded values and a built-in catalog. The execution trace and final summary come from tool outputs. The CLI runs in memory. Use the HTTP service below for durable state and recovery.

## Core verification

The offline example completed five steps across three allowlisted tools with a total of 16 dollars. The live Gemini 3.1 Flash-Lite smoke planned and executed a distinct five-step catalog workflow using all three tool types. Two folders and three markers totaled 12 dollars, with each intermediate result in the trace. The configured project used its Free tier. Eleven offline regression tests passed.

## AF-02 and AF-03 service

The local service persists run state in SQLite. It verifies the complete plan before dispatch, retries transient provider and connector failures at most once, and requests at most one replacement for an invalid plan. The run checks a 45-second cumulative active work budget between attempts, excluding queue time and approval waits. Gemini and holiday requests use socket timeouts of 20 and 4 seconds. Structured events record attempts and outcomes. Run results include active and wall-clock durations and model token usage when supplied.

Configure a demo bearer token in both terminal processes through your local secret manager, as a JSON object in AGENTFLOW_API_TOKENS with the key demo. In the first terminal, start the service in the foreground.

```powershell
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m agentflow serve
```

In the second terminal, submit the offline catalog request and poll the returned run until it completes. Stop the service with Ctrl+C in the first terminal.

```powershell
$token = ($env:AGENTFLOW_API_TOKENS | ConvertFrom-Json).demo
$headers = @{Authorization = "Bearer $token"}
$payload = @{
    request = 'Look up notebook and marker prices, then total the cost of three notebooks and two markers.'
} | ConvertTo-Json
$run = Invoke-RestMethod 'http://127.0.0.1:8080/v1/runs' -Method Post -Headers $headers -ContentType 'application/json' -Body $payload
Invoke-RestMethod "http://127.0.0.1:8080/v1/runs/$($run.run_id)" -Headers $headers
```

After a worker stops, allow its 90-second lease to expire and POST to the run's `/resume` route. A run with a committed plan continues from the next unfinished step. The service retains previous step results and attempts. If planning was interrupted before the plan was committed, submit a new run. The journal stores validated plans and tool results. Request text and credentials are excluded from the journal.

The optional Nager.Date connector reads the entry count and earliest date for supported country and year values. Enable it deliberately with `serve --provider gemini --allow-holidays`. When a run reaches the connector, the run owner reviews the arguments and POSTs `step_id`, `digest`, and `decision` to `/v1/runs/{run_id}/approvals`. The approval expires after five minutes and is consumed once for that logical read. Approved transient reads may retry within the same step. Tests exercise the connector over the real local API with a mocked Nager.Date response.

The live connector smoke requested the 2026 Austria listing after owner approval. Nager.Date returned 20 entries with first date 2026-01-01. Before approval, the run was paused and its execution trace was empty.

## AF-04 evaluation

The [evaluation report](evaluation/README.md) records the fixed 21-case scripted suite, metric definitions, and separately verified live smoke results. The scripted benchmark passed all 21 cases and the full test suite passed 28 tests. The scripted tool-selection and recovery rates measure the runtime against labeled inputs.

## Deployment

See the [deployment guide](docs/DEPLOYMENT.md) for a pinned Docker image, authenticated API smoke, and SQLite persistence across server recreation. The default Compose service uses the offline demo planner. The [passing hosted run](https://github.com/Mithileshan/AgentFlow/actions/runs/46117063127) verified the build, offline suite, authenticated API, and SQLite persistence after container recreation.

## Results

The offline CLI looked up two catalog prices, calculated two subtotals, and summed them to $16. The trace shows all five successful steps.

![AgentFlow CLI showing five successful tool steps and a final total of 16 dollars](docs/images/agentflow-workflow-trace.png)

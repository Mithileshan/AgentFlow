# AgentFlow — Multi-Step Task Automation Agent

## Project status

**Under Development — Phase 0: Project Planning and Repository Initialization**

This repository contains the project plan. The architecture, features, and evaluation below describe future work.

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

## Phase 1 planning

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

The run validates the complete proposal before invoking tools. Local tools operate on bounded values and a built-in catalog. The execution trace and final summary come from tool outputs. Persistent state and recovery are planned for AF-02.

## Core verification

The offline example completed five steps across three allowlisted tools with a total of 16 dollars. The live Gemini 3.1 Flash-Lite smoke planned and executed a distinct five-step catalog workflow using all three tool types. Two folders and three markers totaled 12 dollars, with each intermediate result in the trace. The configured project used its Free tier. Eleven offline regression tests passed.

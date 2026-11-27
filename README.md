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

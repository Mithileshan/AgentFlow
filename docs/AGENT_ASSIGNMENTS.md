# Agent assignments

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

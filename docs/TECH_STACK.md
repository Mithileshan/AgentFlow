# Technology stack

Status: proposed. Runtime choices await verification.

| Layer | Choice | Trade-off |
|---|---|---|
| Runtime | Python 3.11+, per-repo venv | Broad support and typed interfaces |
| Contracts | Pydantic | Explicit schemas and strict parsing with an extra dependency |
| Model adapter | LangChain structured-output adapter and a fake provider for tests | Adapter keeps provider behavior out of core logic; provider capabilities still differ |
| HTTP | FastAPI | Reuses Pydantic schemas |
| State | In-memory first, SQLite for durable single-node runs | Simple local setup; single-writer capacity |
| Verification | pytest, HTTP integration tests, deterministic fixtures | Live provider runs need credentials and cost limits |
| Delivery | Docker and GitHub Actions | Reproducible packaging and offline CI |

Planned settings: `AGENTFLOW_PROVIDER`, `AGENTFLOW_MODEL`, `AGENTFLOW_API_KEY`, `AGENTFLOW_DB_PATH`, `AGENTFLOW_MAX_STEPS`, `AGENTFLOW_MAX_ATTEMPTS`, `AGENTFLOW_RUN_TIMEOUT_S`, and `AGENTFLOW_TOOL_TIMEOUT_S`. Validate positive bounded budgets, require credentials only for live providers, and protect secret values from error messages. Document concrete defaults and adapter-specific settings when implemented.

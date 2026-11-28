# Technology stack

Status: proposed. Runtime choices await verification.

| Layer | Choice | Trade-off |
|---|---|---|
| Runtime | Python 3.10+, per-repo venv | Verified locally with Python 3.10 |
| Contracts | Standard-library dataclasses and strict JSON checks | Validation stays explicit with zero runtime dependencies |
| Model adapter | Fixed-endpoint Gemini adapter and a scripted provider for tests | Provider behavior stays outside the engine, and offline tests use no quota |
| HTTP | Standard-library local HTTP service | Keeps the default environment offline-installable; use trusted TLS termination for remote exposure |
| State | In-memory first, SQLite for durable single-node runs | Simple local setup; single-writer capacity |
| Verification | unittest, loopback HTTP tests, deterministic fixtures | Live provider runs need credentials and quota |
| Delivery | Docker and GitHub Actions | Reproducible packaging and offline CI |

Configuration uses process-level `GEMINI_API_KEY`, optional `AGENTFLOW_GEMINI_MODEL`, and service-only `AGENTFLOW_API_TOKENS`. The service CLI controls the database path, host, port, and optional holiday connector. Plans contain at most ten steps. Documented engine limits keep retries and I/O bounded.

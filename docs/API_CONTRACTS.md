# API contracts

The AF-01 CLI and AF-03 HTTP interface are implemented. Local integration tests verify the routes and owner scoping.

| Interface | Input | Success output |
|---|---|---|
| `agentflow run "request"` | Natural-language text, optional JSON output mode | Consolidated result, run status and execution trace |
| `POST /v1/runs` | JSON with `request` | 202 with `run_id` and `status` |
| `GET /v1/runs/{run_id}` | Authorized run ID | 200 with status, result when available, and redacted step summaries |
| `POST /v1/runs/{run_id}/approvals` | Authorized caller and bound approval decision | 202 with revised run status |
| `POST /v1/runs/{run_id}/resume` | Run ID owned by caller | 202 with recovery queued |
| `GET /healthz` | No payload | 200 when process responds |

The service returns a JSON error envelope with `code`, `message` and request ID. Expect 401 for missing or invalid bearer credentials, 404 for missing or inaccessible runs, 409 for stale approval, 422 for invalid input, and 503 for a full queue or unavailable journal. Return tool errors as run outcomes after accepting a request. Scope run and approval lookup to the authenticated principal. The CLI prints failure status and trace with a nonzero exit code on failed execution.

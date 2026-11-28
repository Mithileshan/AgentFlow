# AgentFlow deployment

AgentFlow uses Python 3.10 and the standard library. The container pins an official slim Python image by digest, runs as UID 10001, and keeps SQLite in a named volume. Compose publishes the API on loopback, mounts the container root filesystem read-only, and drops Linux capabilities. The default planner uses a deterministic local fixture and sends no hosted requests.

## Run the documented demo

From the repository root in PowerShell, use the repository environment for the CLI and tests.

```powershell
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m agentflow demo --json
.venv/Scripts/python.exe -m unittest discover -s tests
.venv/Scripts/python.exe -m evaluation.benchmark
```

The CLI demo totals 16 dollars over five steps and returns the tool trace. The benchmark separates scripted recovery and policy results from the live model smokes.

## Run the packaged API

With Docker and Compose available, set an ephemeral token in the current process and start the offline service. Keep this token and any optional Gemini key out of Git, command output, and image builds.

```powershell
$env:AGENTFLOW_API_TOKENS = .venv/Scripts/python.exe -c 'import json, secrets; print(json.dumps(dict(smoke=secrets.token_urlsafe(32))))'
docker compose up --build --wait
$run = .venv/Scripts/python.exe scripts/container_smoke.py
docker compose up --no-build --wait --force-recreate
.venv/Scripts/python.exe scripts/container_smoke.py --run-id $run
docker compose down
```

The smoke rejects an unauthenticated request, submits and verifies the five-step authenticated demo, recreates the server, then reads the saved trace from the same SQLite volume. Normal Compose shutdown leaves the volume available. The documented service is a single-host demo with local bearer-token authentication and no public TLS endpoint. The optional Gemini planner and approved holiday connector are described in the [API contract](API_CONTRACTS.md).

## Verification

The local suite passed 28 tests, the scripted benchmark passed all 21 cases, and the API smoke preserved the authenticated result after native server recreation. Hosted verification builds the pinned image, runs the suite and benchmark without network access, then starts Compose and verifies the API, non-root execution, and persisted run. [GitHub Actions](https://github.com/Mithileshan/AgentFlow/actions)

The hosted verification passed on the deployment checkpoint. [Run 46117063127](https://github.com/Mithileshan/AgentFlow/actions/runs/46117063127)

## Engineering walkthrough

- Explain why plan parsing precedes tool dispatch. The engine can reject unregistered tools and forward references before any step runs.
- Explain what survives interruption. SQLite commits the plan, step outputs and events. The lease controls concurrent workers, and resuming starts after committed steps. A pending request whose plan was never committed must be submitted again.
- Explain what an approval authorizes. It binds a single logical read to the owner, run, step and canonical arguments, and it expires. The optional connector uses a fixed destination and accepts a bounded list of values.
- Debug with plan and event states first. A scripted benchmark isolates execution and policy behavior. Live provider results are limited smoke evidence and can vary with the provider. The local service is for single-host portfolio demonstrations, with no public TLS ingress or distributed worker deployment.

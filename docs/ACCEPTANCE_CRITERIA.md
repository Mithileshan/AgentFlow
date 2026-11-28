# Acceptance criteria

AF-01 through AF-03 acceptance evidence is recorded. AF-04 has passed local evaluation and regression and awaits the reviewed checkpoint. AF-05 is planned.

| Epic | Gate |
|---|---|
| AF-01 | CLI accepts a real task combining at least two distinct tools such as fixture lookup and arithmetic. Three registered tools perform functional work. Schema validation rejects unknown tools and invalid references. Trace and final answer agree with outputs. Verify a real model run separately from deterministic smoke coverage. |
| AF-02 | Test timeout, transient retry, permanent failure, repeated plan detection and durable checkpoint restart. Enforce global budgets and single-use approval bound to step arguments. |
| AF-03 | Authenticated API submits, reports and retrieves a run. A permitted external connector records redacted usage, timestamps and structured results. Scope access to the run owner. |
| AF-04 | Run a fixed task suite with published denominators and defined metrics. Verify prompt injection cannot dispatch unregistered tools or elevate permissions. |
| AF-05 | Build and run the image, execute the documented demo, and verify CI, environment validation and current developer documentation. |

At each gate archive sanitized command output, test reports and run traces in the evidence location linked by the progress tracker. Require review and complete regression before the remote checkpoint.

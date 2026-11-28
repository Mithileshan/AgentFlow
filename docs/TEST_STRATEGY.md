# Test strategy

AF-01 through AF-04 test suites run locally. See the [evaluation report](../evaluation/README.md) for measured evidence.

- Unit tests cover strict parsing, bound checks, typed reference resolution, tool arithmetic and aggregation, registry lookup, state transitions, redaction and approval consumption.
- Integration tests execute dependent tools with a scripted model, reopen the state database, and test HTTP service behavior with real loopback requests. Authorized and unauthorized requests exercise the same repository path.
- End-to-end tests use a repeatable catalog fixture and verify the actual tool outputs, state transitions, consolidated answer and trace. A separately configured live run verifies structured model integration.
- Failure fixtures include timeouts, malformed tool outputs, permanent errors, duplicate steps and replay after restart. Assert terminal states, retry ceilings and append-only trace order.
- Boundary probes use scripted malformed and instruction-following proposals to verify registry, destination and approval enforcement. Connector output is parsed to typed data before being stored.
- Evaluation reports task completion per attempted task, selection accuracy over labeled steps, successful tool calls per executed call, recovered failures per recoverable failure, p50/p95 latency, and model token counts where available. Record sample counts, model, fixture revision and timing environment.

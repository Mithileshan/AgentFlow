# Progress tracker

| Field | Status |
|---|---|
| Current stage | AF-05 production readiness |
| Active task | AF-05.01.01 hosted deployment verification |
| Assigned role | A6 evaluation, A8 review, A0 checkpoint |
| Completed implementation | AF-01 CLI, AF-02 durable orchestration, AF-03 authenticated API and approved connector |
| AF-04 evidence | 21/21 scripted cases and 28/28 regression tests passed. Separate live CLI, API and connector smoke results are documented. |
| Remaining work | Hosted container build and runtime verification |
| Outstanding blockers | Local Docker is unavailable. The hosted workflow verifies the image. |
| Latest verified GitHub checkpoint | [171578f](https://github.com/Mithileshan/AgentFlow/commit/171578f) |
| Next task | Verify the hosted build, API smoke, and persisted run |

## Verified milestones

| Epic | Evidence | Checkpoint |
|---|---|---|
| AF-01 | Five-step offline workflow totaled 16 dollars. Separate Gemini CLI smoke totaled 12 dollars using the three registered local tools. | [02fa5f5](https://github.com/Mithileshan/AgentFlow/commit/02fa5f5) |
| AF-02 | Reloaded SQLite after simulated interruption, resumed remaining steps without repeating committed steps, and exercised retry budgets, malformed replans, expiry and approval replay. | [171578f](https://github.com/Mithileshan/AgentFlow/commit/171578f) |
| AF-03 | Authenticated loopback tests and separate live authenticated Gemini API smoke. A separate approved Austria 2026 Nager.Date read returned 20 entries. | [171578f](https://github.com/Mithileshan/AgentFlow/commit/171578f) |
| AF-04 | [Evaluation and reproducible commands](../evaluation/README.md). | [5436d3e](https://github.com/Mithileshan/AgentFlow/commit/5436d3e) |

## Engineering notes

- **AF-01.** The parser verifies the complete plan using a map from prior step IDs to output-field schemas. The runner resolves strictly typed references in execution order. This keeps runtime behavior and evidence predictable at the cost of serial execution. To debug a failed proposal, inspect the registered argument schema and earlier-step IDs. Interview question: how does validating before execution prevent partial actions when a later step is invalid?
- **AF-02.** SQLite commits each run snapshot and its event in the same transaction. An expiring lease assigns mutation rights to one worker, and the runner reuses completed step outputs after recovery. This carries less operational overhead than an external task queue for one replica. Planning that stops before the proposal is committed requires resubmission. To debug recovery, compare the last `step_finished` event to the next unfinished step. Interview question: what changes if a future tool performs a non-idempotent write?
- **AF-03.** The local API compares hashed bearer credentials and scopes every run lookup to its owner. The optional connector accepts country and year enumerations and requires an approval digest tied to the resolved arguments. The queue bounds concurrent work; localhost and an explicit trusted ingress suit the current single-replica service. To debug an approval failure, compare its step, digest and expiry against the current run. Interview question: why does an approval need to bind the arguments passed after reference resolution?
- **AF-04.** The benchmark separates hand-authored labels, scripted proposals, real local handlers and mocked connector transport. The deterministic suite can catch orchestration regressions cheaply, while separate live smokes verify provider compatibility. To debug a mismatch, inspect the per-case marker, trace and event kinds before looking at aggregates. Interview question: why are three recovered failures and 21 successful tool attempts different denominators?

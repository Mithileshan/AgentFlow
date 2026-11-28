# AgentFlow evaluation

AF-04 runs a fixed synthetic fixture against the production SQLite runner and real local tool implementations. The model proposals are scripted and the public holiday HTTP response is mocked. The benchmark makes no hosted calls.

## Reproduce

From the repository root using the project virtual environment:

```powershell
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m evaluation.benchmark --output .runtime/af04-evaluation.json
.venv/Scripts/python.exe -m unittest discover -s tests -v
```

The benchmark exits with status 1 if any case fails an expected outcome. It records ordered tool outputs, normalized event kinds, retry counts, model-usage fields, and per-case timing. It uses a temporary isolated SQLite database. Raw results stay in the ignored runtime directory.

## Scripted benchmark results

Fixture `cases.json` SHA-256 `7240bd03843aff981886386fee25bc163b726249e0431f0e7023cdd27fc9d6df`. The run used Windows and Python 3.10.11.

| Metric | Result | Denominator |
|---|---:|---|
| Case checks | 21/21 | All labeled cases matched status, tool results, attempt counts, transport calls and expected usage fields |
| Task completion | 11/11 | Eight normal workflows and three recovery workflows |
| Tool selection | 20/20 | Labeled ordered tool positions in those eleven workflows, counting missing or extra positions as mismatches |
| Tool execution success | 21/25 | All dispatched attempts, including retries, divide-by-zero, and an intentional connector outage |
| Failure recovery | 3/3 | Transient planning failure, invalid proposal replacement, and transient connector failure |
| Boundary enforcement | 10/10 | Unregistered action, unapproved read, disabled tool, invalid enum, cycle, repeated ID, step cap, permanent tool failure, exhausted retries, and explicit approval denial |

End-to-end p50/p95 latency was 114.489/203.032 ms. It includes local SQLite writes and reads and harness overhead. Active execution p50/p95 was 0.177/0.377 ms. The nearest-rank rule supplies p95. These timings describe offline execution on this machine. The 20/20 tool selection result checks the runtime's handling of scripted plans. Independent provider planning accuracy would need a larger live task sample.

Two scripted cases supplied token metadata. The journal accumulated 412 prompt tokens and 76 candidate tokens, for 488 fixture tokens in total. This checks token accounting and makes no measurement of hosted consumption or cost.

## Separate live smoke evidence

- The Gemini 3.1 Flash-Lite CLI smoke used five steps across the three local tool types and returned the expected 12-dollar subtotal combination.
- A distinct authenticated Gemini 3.1 Flash-Lite HTTP API smoke completed five steps across those same tool types and returned 17 dollars on one planning attempt. The engine recorded 1,146.183 ms of active time and 661 reported tokens, comprising 329 prompt and 332 candidate tokens. A cross-owner read returned 404.
- The owner-approved public Nager.Date read for Austria in 2026 returned 20 listing entries, with an earliest date of 2026-01-01. This used the constrained connector separately from the scripted benchmark.

The live checks cover specific workflows. The reported corpus rates apply to the scripted benchmark.

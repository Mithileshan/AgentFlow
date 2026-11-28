"""Execute a fully validated plan and summarize recorded tool outcomes."""

from dataclasses import dataclass
from time import perf_counter
from uuid import uuid4

from .contracts import MAX_STEPS, PlanError, Reference, parse_plan, validate_request
from .planner import Planner, PlannerUnavailable
from .tools import TOOLS


@dataclass(frozen=True)
class TraceEntry:
    step_id: str
    tool: str
    status: str
    arguments: dict
    output: dict | None
    duration_ms: float


@dataclass(frozen=True)
class RunResult:
    run_id: str
    status: str
    answer: str
    trace: tuple[TraceEntry, ...]
    error: str | None = None


def resolve(value: object, outputs: dict[str, dict]) -> object:
    if isinstance(value, Reference):
        return outputs[value.step][value.field]
    if isinstance(value, list):
        return [resolve(item, outputs) for item in value]
    return value


def summarize(trace: list[TraceEntry]) -> str:
    statements = []
    for step in trace:
        if step.output is None:
            continue
        args = step.arguments
        output = step.output
        if step.tool == "catalog_lookup":
            text = f"{args['item']} costs ${output['unit_price']} per unit"
        elif step.tool == "calculate":
            text = f"{args['operation']}({args['left']}, {args['right']}) = {output['value']}"
        elif step.tool == "aggregate":
            text = f"{args['operation']}({', '.join(map(str, args['values']))}) = {output['value']}"
        else:
            text = f"{args['country']} {args['year']} has {output['entry_count']} listed public holidays"
            if output["first_date"]:
                text += f", first on {output['first_date']}"
        statements.append(f"{text} [{step.step_id}]")
    return ". ".join(statements) + "." if statements else "No steps completed."


def run(request: str, planner: Planner, max_steps: int = MAX_STEPS) -> RunResult:
    run_id = uuid4().hex
    request = validate_request(request)
    if type(max_steps) is not int or not 1 <= max_steps <= MAX_STEPS:
        raise ValueError(f"Maximum steps must be in 1–{MAX_STEPS}.")
    try:
        plan = parse_plan(planner.propose(request, max_steps), max_steps)
    except (PlanError, PlannerUnavailable) as error:
        return RunResult(run_id, "failed", "No steps completed.", (), str(error))
    outputs = {}
    trace = []
    for step in plan:
        arguments = {key: resolve(value, outputs) for key, value in step.arguments.items()}
        started = perf_counter()
        try:
            result = TOOLS[step.tool].invoke(arguments)
        except (ArithmeticError, ValueError):
            trace.append(TraceEntry(
                step.id, step.tool, "failed", arguments, None,
                round((perf_counter() - started) * 1000, 3),
            ))
            return RunResult(
                run_id, "partial" if outputs else "failed", summarize(trace), tuple(trace),
                "Tool execution failed; later steps were skipped.",
            )
        outputs[step.id] = result
        trace.append(TraceEntry(
            step.id, step.tool, "succeeded", arguments, result,
            round((perf_counter() - started) * 1000, 3),
        ))
    return RunResult(run_id, "succeeded", summarize(trace), tuple(trace))

"""Strict parsing and verification of model-proposed plans."""

from dataclasses import dataclass
import json
import re

from .tools import Field, LIST_LIMIT, NUMBER, TOOLS, Tool

MAX_STEPS = 10
MAX_REQUEST_LENGTH = 2000
PLAN_LIMIT = 24_000
IDENTIFIER = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{0,31}\Z")


class PlanError(ValueError):
    """Invalid plan rejected before tools run."""


@dataclass(frozen=True)
class Reference:
    step: str
    field: str


@dataclass(frozen=True)
class Step:
    id: str
    tool: str
    arguments: dict


def validate_request(value: str) -> str:
    value = value.strip()
    if not 1 <= len(value) <= MAX_REQUEST_LENGTH:
        raise ValueError(f"Request must contain 1–{MAX_REQUEST_LENGTH} characters.")
    return value


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    value = {}
    for name, item in pairs:
        if name in value:
            raise PlanError("Duplicate JSON field.")
        value[name] = item
    return value


def parse_argument(value: object, field: Field, known: dict[str, dict[str, Field]]) -> object:
    if type(value) is dict:
        if value.keys() != {"step", "field"} or any(type(item) is not str for item in value.values()):
            raise PlanError("Malformed output reference.")
        output = known.get(value["step"], {}).get(value["field"])
        if output != field:
            raise PlanError("Output reference must target a compatible field on an earlier step.")
        return Reference(value["step"], value["field"])
    if field.kind == "numbers" and type(value) is list and 1 <= len(value) <= LIST_LIMIT:
        return [parse_argument(item, NUMBER, known) for item in value]
    if not field.accepts(value):
        raise PlanError("Tool argument violates its schema.")
    return value


def validate_step_limit(max_steps: int) -> None:
    if type(max_steps) is not int or not 1 <= max_steps <= MAX_STEPS:
        raise ValueError(f"Maximum steps must be in 1–{MAX_STEPS}.")


def parse_plan(raw: str, max_steps: int = MAX_STEPS, registry: dict[str, Tool] | None = None) -> tuple[Step, ...]:
    validate_step_limit(max_steps)
    registry = TOOLS if registry is None else registry
    if not isinstance(raw, str) or len(raw) > PLAN_LIMIT:
        raise PlanError("Plan payload is not text or exceeds the size limit.")
    try:
        plan = json.loads(raw, object_pairs_hook=unique_object)
    except (ValueError, RecursionError) as error:
        raise PlanError("Plan must be valid JSON with unique keys.") from error
    if type(plan) is not dict or plan.keys() != {"steps"} or type(plan["steps"]) is not list:
        raise PlanError("Plan must contain a steps list.")
    if not 1 <= len(plan["steps"]) <= max_steps:
        raise PlanError(f"Plan must contain 1–{max_steps} steps.")
    known = {}
    verified = []
    for step in plan["steps"]:
        if type(step) is not dict or step.keys() != {"id", "tool", "arguments"}:
            raise PlanError("Step fields must be id, tool and arguments.")
        step_id, name, args = step["id"], step["tool"], step["arguments"]
        if type(step_id) is not str or not IDENTIFIER.fullmatch(step_id) or step_id in known:
            raise PlanError("Step IDs must be valid and unique.")
        if type(name) is not str or name not in registry:
            raise PlanError("Tool is not registered.")
        tool = registry[name]
        if type(args) is not dict or args.keys() != tool.inputs.keys():
            raise PlanError("Tool argument names do not match the schema.")
        parsed = {key: parse_argument(args[key], field, known) for key, field in tool.inputs.items()}
        verified.append(Step(step_id, name, parsed))
        known[step_id] = tool.outputs
    return tuple(verified)

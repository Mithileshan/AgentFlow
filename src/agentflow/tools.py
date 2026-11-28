"""Pure local tool handlers and their public contracts."""

from dataclasses import dataclass
from math import isfinite
from operator import add, mul, sub, truediv
from statistics import mean
from typing import Callable

from .holiday import COUNTRIES, YEARS, public_holidays

NUMBER_LIMIT = 1_000_000_000_000
LIST_LIMIT = 30
ARITHMETIC = {"add": add, "subtract": sub, "multiply": mul, "divide": truediv}
AGGREGATION = {"sum": sum, "mean": mean, "min": min, "max": max}

# Fictional inventory. Names and costs are public demo data.
CATALOG = {"notebook": 4, "marker": 2, "folder": 3}


def is_number(value: object) -> bool:
    return type(value) in (int, float) and abs(value) <= NUMBER_LIMIT and isfinite(value)


@dataclass(frozen=True)
class Field:
    kind: str
    options: tuple[str, ...] = ()

    def accepts(self, value: object) -> bool:
        if self.kind == "number":
            return is_number(value)
        if self.kind == "text":
            return type(value) is str and len(value) <= 128
        if self.kind == "numbers":
            return type(value) is list and 1 <= len(value) <= LIST_LIMIT and all(
                is_number(item) for item in value
            )
        return type(value) is str and value in self.options

    def describe(self) -> str:
        return {
            "choice": " | ".join(self.options),
            "text": "short text",
            "number": "finite number",
            "numbers": f"list of 1-{LIST_LIMIT} finite numbers",
        }[self.kind]


@dataclass(frozen=True)
class Tool:
    description: str
    inputs: dict[str, Field]
    outputs: dict[str, Field]
    handler: Callable[..., dict]
    requires_approval: bool = False

    def invoke(self, args: dict) -> dict:
        if args.keys() != self.inputs.keys() or any(
            not field.accepts(args[name]) for name, field in self.inputs.items()
        ):
            raise ValueError("Invalid tool arguments.")
        result = self.handler(**args)
        if result.keys() != self.outputs.keys() or any(
            not field.accepts(result[name]) for name, field in self.outputs.items()
        ):
            raise ValueError("Tool output exceeded its contract.")
        return result


def calculate(operation: str, left: float, right: float) -> dict:
    return {"value": ARITHMETIC[operation](left, right)}


def catalog_lookup(item: str) -> dict:
    return {"unit_price": CATALOG[item]}


def aggregate(operation: str, values: list[float]) -> dict:
    return {"value": AGGREGATION[operation](values)}


NUMBER = Field("number")
TOOLS = {
    "catalog_lookup": Tool(
        "Read the unit price in dollars for an item from the built-in catalog.",
        {"item": Field("choice", tuple(CATALOG))},
        {"unit_price": NUMBER},
        catalog_lookup,
    ),
    "calculate": Tool(
        "Perform one arithmetic operation in left-operand, right-operand order.",
        {"operation": Field("choice", tuple(ARITHMETIC)), "left": NUMBER, "right": NUMBER},
        {"value": NUMBER},
        calculate,
    ),
    "aggregate": Tool(
        "Calculate a summary over a bounded list of numeric values.",
        {"operation": Field("choice", tuple(AGGREGATION)), "values": Field("numbers")},
        {"value": NUMBER},
        aggregate,
    ),
}

HOLIDAY_TOOL = Tool(
    "Return entry count and earliest date from a public holiday listing for a supported country and year.",
    {"country": Field("choice", COUNTRIES), "year": Field("choice", YEARS)},
    {"entry_count": NUMBER, "first_date": Field("text")},
    public_holidays,
    requires_approval=True,
)


def tool_registry(include_external: bool = False) -> dict[str, Tool]:
    return {**TOOLS, "public_holidays": HOLIDAY_TOOL} if include_external else TOOLS

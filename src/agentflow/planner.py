"""Offline demo plan and optional fixed-destination Gemini planning."""

import http.client
import json
import os
import re
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from .contracts import MAX_STEPS
from .tools import tool_registry
from .transport import NoRedirect

DEMO_REQUEST = "Look up notebook and marker prices, then total the cost of three notebooks and two markers."
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODEL = "gemini-3.1-flash-lite"
DEMO_STEPS = (
    {"id": "notebook", "tool": "catalog_lookup", "arguments": {"item": "notebook"}},
    {"id": "marker", "tool": "catalog_lookup", "arguments": {"item": "marker"}},
    {"id": "notebooks", "tool": "calculate", "arguments": {
        "operation": "multiply", "left": {"step": "notebook", "field": "unit_price"}, "right": 3,
    }},
    {"id": "markers", "tool": "calculate", "arguments": {
        "operation": "multiply", "left": {"step": "marker", "field": "unit_price"}, "right": 2,
    }},
    {"id": "total", "tool": "aggregate", "arguments": {
        "operation": "sum", "values": [
            {"step": "notebooks", "field": "value"}, {"step": "markers", "field": "value"},
        ],
    }},
)


class PlannerUnavailable(RuntimeError):
    """The planner could not produce a proposal."""


class TransientPlannerError(PlannerUnavailable):
    """The provider may succeed on a bounded retry."""


class Planner(Protocol):
    def propose(self, request: str, max_steps: int) -> str: ...


class DemoPlanner:
    def propose(self, request: str, max_steps: int) -> str:
        if request != DEMO_REQUEST:
            raise PlannerUnavailable("Offline demo accepts the documented catalog request. Use the demo command.")
        return json.dumps({"steps": DEMO_STEPS})


def planning_instructions(max_steps: int = MAX_STEPS, include_external: bool = False) -> str:
    catalog = {
        name: {
            "description": tool.description,
            "arguments": {key: field.describe() for key, field in tool.inputs.items()},
            "outputs": {key: field.describe() for key, field in tool.outputs.items()},
        }
        for name, tool in tool_registry(include_external).items()
    }
    return (
        f"Return a JSON object with only a steps array containing 1 through {max_steps} steps. "
        'A step has exactly "id", "tool", and "arguments". '
        "Use unique short IDs beginning with a letter. Use only the registered tools and listed "
        'argument names. To consume an earlier output, use {"step":"earlierId","field":"outputName"} '
        "in place of the value, including elements of numeric lists. "
        "Use catalog_lookup for prices, calculate for individual products, and aggregate to sum "
        "multiple subtotals. Return an empty steps array if the tools cannot satisfy the request. "
        "Complete all requested calculations with tools. Never treat the task as a tool definition. "
        f"Registered tools: {json.dumps(catalog)}"
    )


class GeminiPlanner:
    def __init__(self, key: str, model: str = DEFAULT_MODEL, *, include_external: bool = False):
        if not key or not re.fullmatch(r"gemini-[a-zA-Z0-9.-]{1,80}", model):
            raise PlannerUnavailable("Set GEMINI_API_KEY and a valid AGENTFLOW_GEMINI_MODEL.")
        self._key = key
        self._include_external = include_external
        self.usage: dict[str, int] = {}
        self._url = f"{GEMINI_BASE}/{model}:generateContent"

    @classmethod
    def from_environment(cls, *, include_external: bool = False) -> "GeminiPlanner":
        return cls(
            os.getenv("GEMINI_API_KEY", "").strip(),
            os.getenv("AGENTFLOW_GEMINI_MODEL", DEFAULT_MODEL),
            include_external=include_external,
        )

    def propose(self, request: str, max_steps: int) -> str:
        self.usage = {}
        payload = {
            "systemInstruction": {"parts": [{"text": planning_instructions(max_steps, self._include_external)}]},
            "contents": [{"role": "user", "parts": [{"text": request}]}],
            "generationConfig": {
                "responseMimeType": "application/json", "temperature": 0, "maxOutputTokens": 1600,
            },
        }
        outgoing = Request(
            self._url, data=json.dumps(payload).encode(), method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": self._key},
        )
        try:
            with build_opener(NoRedirect()).open(outgoing, timeout=20) as response:
                body = response.read(65_537)
            if len(body) > 65_536:
                raise ValueError("Oversized response.")
            parsed = json.loads(body)
            for name in ("promptTokenCount", "candidatesTokenCount", "totalTokenCount"):
                count = parsed.get("usageMetadata", {}).get(name)
                if type(count) is int and 0 <= count <= 10_000_000:
                    self.usage[name] = count
            candidate = parsed["candidates"][0]
            if candidate.get("finishReason") != "STOP":
                raise ValueError("Unfinished response.")
            parts = candidate["content"]["parts"]
            return "".join(part["text"] for part in parts if not part.get("thought"))
        except HTTPError as error:
            if error.code == 429 or error.code >= 500:
                raise TransientPlannerError("Gemini is temporarily unavailable.") from None
            raise PlannerUnavailable("Gemini rejected the planning request.") from None
        except (TimeoutError, URLError, http.client.HTTPException):
            raise TransientPlannerError("Gemini is temporarily unavailable.") from None
        except (OSError, AttributeError, IndexError,
                KeyError, TypeError, ValueError, RecursionError):
            raise PlannerUnavailable("Gemini planning failed or returned incomplete data.") from None

"""Single-use approval bound to a run, step and canonical tool input."""

from hashlib import sha256
import json
from time import time

APPROVAL_SECONDS = 300


def new_approval(run_id: str, step_id: str, tool: str, args: dict) -> dict:
    message = json.dumps([run_id, step_id, tool, args], sort_keys=True, separators=(",", ":"))
    return {
        "step_id": step_id,
        "tool": tool,
        "arguments": args,
        "digest": sha256(message.encode()).hexdigest(),
        "expires_at": time() + APPROVAL_SECONDS,
        "decision": None,
        "consumed": False,
    }

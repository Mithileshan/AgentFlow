"""Verify the packaged offline API over the published local port."""

from argparse import ArgumentParser
from http.client import HTTPConnection
import json
import os
import re
from time import monotonic, sleep

REQUEST = "Look up notebook and marker prices, then total the cost of three notebooks and two markers."


def call(port: int, method: str, path: str, *, token: str = "", payload: dict | None = None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload)
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


def verify_run(port: int, token: str, run_id: str) -> None:
    deadline = monotonic() + 10
    while monotonic() < deadline:
        status, state = call(port, "GET", f"/v1/runs/{run_id}", token=token)
        if status != 200:
            raise SystemExit(f"Expected authenticated run status 200, received {status}.")
        if state["status"] == "succeeded":
            tools = {step["tool"] for step in state["trace"]}
            if (
                tools != {"catalog_lookup", "calculate", "aggregate"}
                or len(state["trace"]) != 5
                or state["trace"][-1]["output"] != {"value": 16}
            ):
                raise SystemExit("Container demo did not return the expected trace and total.")
            return
        if state["status"] in {"failed", "partial", "awaiting_approval"}:
            raise SystemExit(f"Container demo reached unexpected status {state['status']}.")
        sleep(0.1)
    raise SystemExit("Container demo failed to complete before the smoke deadline.")


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", help="Check that a prior result survived container recreation.")
    args = parser.parse_args()
    port = int(os.getenv("AGENTFLOW_PORT", "8080"))
    token = json.loads(os.environ["AGENTFLOW_API_TOKENS"])["smoke"]
    if args.run_id:
        if not re.fullmatch(r"[a-f0-9]{32}", args.run_id):
            parser.error("Run ID must be a 32-digit lowercase hexadecimal value.")
        verify_run(port, token, args.run_id)
        print("Authenticated run survived container recreation.")
        return
    status, _ = call(port, "POST", "/v1/runs", payload={"request": REQUEST})
    if status != 401:
        raise SystemExit(f"Expected uncredentialed status 401, received {status}.")
    status, submitted = call(port, "POST", "/v1/runs", token=token, payload={"request": REQUEST})
    if status != 202:
        raise SystemExit(f"Expected authenticated submission status 202, received {status}.")
    run_id = submitted["run_id"]
    verify_run(port, token, run_id)
    print(run_id)


if __name__ == "__main__":
    main()

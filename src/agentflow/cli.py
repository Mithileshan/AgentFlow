"""Command-line entry point for local demonstrations and live planning."""

from argparse import ArgumentParser
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .contracts import MAX_STEPS
from .planner import DEMO_REQUEST, DemoPlanner, GeminiPlanner, PlannerUnavailable
from .runner import run


def main(argv: list[str] | None = None) -> int:
    parser = ArgumentParser(prog="agentflow")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="Run the reproducible catalog demonstration offline.")
    demo.add_argument("--json", action="store_true")
    execute = commands.add_parser("run", help="Propose and execute an allowlisted tool plan.")
    execute.add_argument("request")
    execute.add_argument("--provider", choices=["demo", "gemini"], default="demo")
    execute.add_argument("--max-steps", type=int, choices=range(1, MAX_STEPS + 1), default=MAX_STEPS)
    execute.add_argument("--json", action="store_true")
    serve = commands.add_parser("serve", help="Start the authenticated durable HTTP service.")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8080)
    serve.add_argument("--db", type=Path, default=Path(".runtime/agentflow.db"))
    serve.add_argument("--provider", choices=["demo", "gemini"], default="demo")
    serve.add_argument("--allow-holidays", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "serve":
        return serve_api(args)

    try:
        if args.command == "demo":
            result = run(DEMO_REQUEST, DemoPlanner())
        else:
            planner = GeminiPlanner.from_environment() if args.provider == "gemini" else DemoPlanner()
            result = run(args.request, planner, args.max_steps)
    except (PlannerUnavailable, ValueError) as error:
        if args.json:
            print(json.dumps({"status": "failed", "error": str(error)}))
        else:
            print(str(error), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(asdict(result), indent=2, allow_nan=False))
    else:
        print(f"Run {result.run_id} [{result.status}]")
        print(result.answer)
        for step in result.trace:
            print(f"  {step.step_id} {step.tool}: {step.status} ({step.duration_ms:.3f} ms)")
        if result.error:
            print(result.error, file=sys.stderr)
    return 0 if result.status == "succeeded" else 1


def serve_api(args) -> int:
    from .api import AgentFlowServer, tokens_from_environment
    from .engine import RunEngine
    from .state import Journal

    def planner_factory():
        return (
            GeminiPlanner.from_environment(include_external=args.allow_holidays)
            if args.provider == "gemini" else DemoPlanner()
        )

    try:
        tokens = tokens_from_environment()
        planner_factory()
        engine = RunEngine(Journal(args.db), include_external=args.allow_holidays)
        with AgentFlowServer((args.host, args.port), engine, planner_factory, tokens) as server:
            host, port = server.server_address[:2]
            print(f"AgentFlow listening on {host}:{port}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, PlannerUnavailable, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0

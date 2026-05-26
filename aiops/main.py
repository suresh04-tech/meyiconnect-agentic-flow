#!/usr/bin/env python3
"""
AIOps Platform — CLI entry point.

Usage:
    # Start the API server
    python main.py api

    # Run an investigation directly from CLI
    python main.py investigate --alarm-json '{"alarm_name": "ALB-5XX-Spike", ...}'

    # Simulate a test incident
    python main.py simulate
"""

import sys
import json
import argparse


def start_api():
    import uvicorn
    from config import get_settings
    s = get_settings()
    uvicorn.run("api.main:app", host="0.0.0.0", port=s.api_port, reload=True)


def run_investigate(alarm_json: str):
    from workflows.investigation_graph import run_investigation
    alarm = json.loads(alarm_json)
    final_state = run_investigation(alarm)
    print(json.dumps({
        "incident_id": final_state["incident_id"],
        "root_cause": final_state["rca"].get("root_cause"),
        "confidence": final_state["rca"].get("confidence_score"),
    }, indent=2))


def simulate():
    import subprocess
    subprocess.run([sys.executable, "scripts/simulate_incident.py"])


def main():
    parser = argparse.ArgumentParser(description="AIOps Platform")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("api", help="Start the FastAPI server")

    inv = sub.add_parser("investigate", help="Run an investigation from the CLI")
    inv.add_argument("--alarm-json", required=True, help="JSON alarm payload")

    sub.add_parser("simulate", help="Run a simulated test incident")

    args = parser.parse_args()

    if args.command == "api":
        start_api()
    elif args.command == "investigate":
        run_investigate(args.alarm_json)
    elif args.command == "simulate":
        simulate()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

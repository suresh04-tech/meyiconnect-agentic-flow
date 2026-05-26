#!/usr/bin/env python3
"""
Simulate an ALB 5XX spike incident.
Use this to test the full investigation flow locally without a real CloudWatch alarm.

Usage:
    python scripts/simulate_incident.py
"""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from workflows.investigation_graph import run_investigation


SAMPLE_ALARM = {
    "alarm_name": "ALB-5XX-Error-Spike",
    "service": "frontend-alb",
    "severity": "high",
    "region": "us-east-1",

    # Replace with your real AWS resource identifiers
    "alb_name": "my-frontend-alb",
    "alb_arn_suffix": "app/my-frontend-alb/abc123def456",
    "target_group_arn": "arn:aws:elasticloadbalancing:us-east-1:123456789:targetgroup/my-tg/xyz",
    "ecs_cluster": "production-cluster",
    "ecs_service": "frontend-service",
    "rds_instance": "prod-postgres-01",
    "log_groups": [
        "/ecs/frontend-service",
        "/aws/rds/instance/prod-postgres-01/postgresql",
    ],

    # Metadata
    "alarm_description": "ALB 5XX error rate exceeded 5% for 5 consecutive minutes",
    "triggered_at": "2024-01-15T14:32:00Z",
}


def main():
    print("=" * 60)
    print("AIOps Investigation Platform — Incident Simulation")
    print("=" * 60)
    print(f"\nAlarm: {SAMPLE_ALARM['alarm_name']}")
    print(f"Service: {SAMPLE_ALARM['service']}")
    print(f"Severity: {SAMPLE_ALARM['severity']}")
    print("\nStarting investigation...\n")

    final_state = run_investigation(SAMPLE_ALARM)

    print("\n" + "=" * 60)
    print("INVESTIGATION COMPLETE")
    print("=" * 60)

    rca = final_state.get("rca", {})
    print(f"\n📍 Incident ID: {final_state['incident_id']}")
    print(f"🔍 Root Cause: {rca.get('root_cause', 'Not determined')}")
    print(f"📊 Confidence: {rca.get('confidence_score', 0):.0%}")

    print("\n📋 Causal Chain:")
    for i, step in enumerate(rca.get("causal_chain", []), 1):
        print(f"  {i}. {step}")

    print("\n🛠  Immediate Remediation:")
    remediation = final_state.get("remediation", {})
    for action in remediation.get("immediate_actions", []):
        print(f"  Step {action.get('step')}: {action.get('action')}")
        if action.get("command"):
            print(f"    Command: {action.get('command')}")

    print("\n" + "=" * 60)
    print(f"\nFull details available at: GET /api/v1/incidents/{final_state['incident_id']}/rca")

    # Write output to file
    output_path = f"incident_{final_state['incident_id']}.json"
    with open(output_path, "w") as f:
        json.dump({
            "incident_id": final_state["incident_id"],
            "rca": rca,
            "remediation": remediation,
        }, f, indent=2, default=str)
    print(f"Full JSON output written to: {output_path}")


if __name__ == "__main__":
    main()

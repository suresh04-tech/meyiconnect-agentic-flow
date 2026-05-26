"""CloudTrail tool functions."""

import boto3
from datetime import datetime, timedelta, timezone
from langchain_core.tools import tool

_ct = None


def _client():
    global _ct
    if _ct is None:
        _ct = boto3.client("cloudtrail")
    return _ct


@tool
def get_recent_cloudtrail_events(
    resource_name: str = None,
    event_names: list[str] = None,
    username: str = None,
    lookback_minutes: int = 60,
    max_results: int = 50,
) -> dict:
    """
    Search CloudTrail for recent API events.
    Useful for detecting recent deployments, config changes, or access patterns.

    Args:
        resource_name: optional resource name to filter
        event_names: optional list of API call names e.g. ['UpdateService', 'CreateDeployment']
        username: optional IAM user/role to filter by
        lookback_minutes: time window
        max_results: max events to return
    """
    end = datetime.now(timezone.utc)
    start = end - timedelta(minutes=lookback_minutes)

    lookup_attrs = []
    if resource_name:
        lookup_attrs.append({"AttributeKey": "ResourceName", "AttributeValue": resource_name})
    if username:
        lookup_attrs.append({"AttributeKey": "Username", "AttributeValue": username})

    # CloudTrail lookup_events supports only ONE attribute at a time
    attr = lookup_attrs[0] if lookup_attrs else {"AttributeKey": "ReadOnly", "AttributeValue": "false"}

    response = _client().lookup_events(
        LookupAttributes=[attr],
        StartTime=start,
        EndTime=end,
        MaxResults=max_results,
    )

    events = response.get("Events", [])

    # Client-side filter for event names if requested
    if event_names:
        events = [e for e in events if e.get("EventName") in event_names]

    return {
        "window_minutes": lookback_minutes,
        "event_count": len(events),
        "events": [
            {
                "time": str(e["EventTime"]),
                "event_name": e["EventName"],
                "user": e.get("Username", ""),
                "source": e.get("EventSource", ""),
                "resources": [
                    {"type": r.get("ResourceType", ""), "name": r.get("ResourceName", "")}
                    for r in e.get("Resources", [])
                ],
            }
            for e in events
        ],
    }


@tool
def get_recent_deployments(service_name: str, lookback_minutes: int = 120) -> dict:
    """
    Look for recent ECS UpdateService or CodeDeploy CreateDeployment events
    that might correlate with an incident.

    Args:
        service_name: ECS service name (used as resource filter)
        lookback_minutes: how far back to look
    """
    ecs_events = get_recent_cloudtrail_events.invoke({
        "resource_name": service_name,
        "event_names": ["UpdateService", "CreateDeployment", "RegisterTaskDefinition"],
        "lookback_minutes": lookback_minutes,
    })

    return {
        "service": service_name,
        "recent_deployment_events": ecs_events["events"],
        "deployment_count": len(ecs_events["events"]),
        "note": "Deployments within the window may correlate with the incident.",
    }

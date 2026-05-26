"""ECS tool functions."""

import boto3
from langchain_core.tools import tool

_ecs = None


def _client():
    global _ecs
    if _ecs is None:
        _ecs = boto3.client("ecs")
    return _ecs


@tool
def describe_ecs_service(cluster: str, service: str) -> dict:
    """
    Describe an ECS service: deployments, task counts, running status.

    Args:
        cluster: ECS cluster name or ARN
        service: ECS service name or ARN
    """
    response = _client().describe_services(cluster=cluster, services=[service])
    services = response.get("services", [])
    if not services:
        return {"error": f"Service '{service}' not found in cluster '{cluster}'"}

    svc = services[0]
    return {
        "service_name": svc["serviceName"],
        "cluster": cluster,
        "status": svc["status"],
        "desired_count": svc["desiredCount"],
        "running_count": svc["runningCount"],
        "pending_count": svc["pendingCount"],
        "task_definition": svc["taskDefinition"],
        "deployments": [
            {
                "id": d["id"],
                "status": d["status"],
                "desired": d["desiredCount"],
                "running": d["runningCount"],
                "created_at": str(d.get("createdAt", "")),
                "updated_at": str(d.get("updatedAt", "")),
            }
            for d in svc.get("deployments", [])
        ],
        "events": [e["message"] for e in svc.get("events", [])[:5]],
    }


@tool
def list_ecs_tasks(cluster: str, service: str, status: str = "RUNNING") -> dict:
    """
    List ECS tasks for a given service.

    Args:
        cluster: ECS cluster name
        service: ECS service name
        status: RUNNING | STOPPED | PENDING
    """
    response = _client().list_tasks(cluster=cluster, serviceName=service, desiredStatus=status)
    task_arns = response.get("taskArns", [])
    if not task_arns:
        return {"service": service, "status": status, "tasks": []}

    desc = _client().describe_tasks(cluster=cluster, tasks=task_arns)
    tasks = desc.get("tasks", [])

    return {
        "service": service,
        "status": status,
        "task_count": len(tasks),
        "tasks": [
            {
                "task_arn": t["taskArn"].split("/")[-1],
                "last_status": t["lastStatus"],
                "health": t.get("healthStatus", "UNKNOWN"),
                "started_at": str(t.get("startedAt", "")),
                "stopped_reason": t.get("stoppedReason", ""),
                "containers": [
                    {
                        "name": c["name"],
                        "status": c["lastStatus"],
                        "exit_code": c.get("exitCode"),
                        "reason": c.get("reason", ""),
                    }
                    for c in t.get("containers", [])
                ],
            }
            for t in tasks
        ],
    }


@tool
def describe_scaling_activities(cluster: str, service: str, max_results: int = 10) -> dict:
    """
    Get recent auto-scaling activities for an ECS service.

    Args:
        cluster: ECS cluster name
        service: ECS service name
        max_results: number of recent activities to return
    """
    aas = boto3.client("application-autoscaling")
    resource_id = f"service/{cluster}/{service}"

    response = aas.describe_scaling_activities(
        ServiceNamespace="ecs",
        ResourceId=resource_id,
        MaxResults=max_results,
    )
    activities = response.get("ScalingActivities", [])
    return {
        "resource": resource_id,
        "activity_count": len(activities),
        "activities": [
            {
                "cause": a.get("Cause", ""),
                "description": a.get("Description", ""),
                "status": a.get("StatusCode", ""),
                "start_time": str(a.get("StartTime", "")),
            }
            for a in activities
        ],
    }


@tool
def get_task_stopped_reasons(cluster: str, service: str) -> dict:
    """
    Get stopped tasks and their stop reasons — useful for crash diagnosis.

    Args:
        cluster: ECS cluster name
        service: ECS service name
    """
    response = _client().list_tasks(cluster=cluster, serviceName=service, desiredStatus="STOPPED")
    task_arns = response.get("taskArns", [])[:10]  # Last 10 stopped tasks
    if not task_arns:
        return {"service": service, "stopped_tasks": []}

    desc = _client().describe_tasks(cluster=cluster, tasks=task_arns)
    return {
        "service": service,
        "stopped_tasks": [
            {
                "task_id": t["taskArn"].split("/")[-1],
                "stopped_reason": t.get("stoppedReason", "No reason given"),
                "stopped_at": str(t.get("stoppedAt", "")),
                "exit_codes": [
                    {"container": c["name"], "exit_code": c.get("exitCode")}
                    for c in t.get("containers", [])
                ],
            }
            for t in desc.get("tasks", [])
        ],
    }

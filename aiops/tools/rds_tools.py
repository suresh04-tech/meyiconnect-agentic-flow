"""RDS tool functions."""

import boto3
from datetime import datetime, timedelta, timezone
from langchain_core.tools import tool

_rds = None
_cw = None


def _rds_client():
    global _rds
    if _rds is None:
        _rds = boto3.client("rds")
    return _rds


def _cw_client():
    global _cw
    if _cw is None:
        _cw = boto3.client("cloudwatch")
    return _cw


def _get_rds_metric(instance_id: str, metric: str, lookback: int = 30) -> dict:
    end = datetime.now(timezone.utc)
    start = end - timedelta(minutes=lookback)
    r = _cw_client().get_metric_statistics(
        Namespace="AWS/RDS",
        MetricName=metric,
        Dimensions=[{"Name": "DBInstanceIdentifier", "Value": instance_id}],
        StartTime=start,
        EndTime=end,
        Period=300,
        Statistics=["Average", "Maximum"],
    )
    pts = sorted(r.get("Datapoints", []), key=lambda d: d["Timestamp"])
    return {
        "latest_avg": pts[-1]["Average"] if pts else None,
        "latest_max": pts[-1]["Maximum"] if pts else None,
        "datapoints": [
            {"ts": str(d["Timestamp"]), "avg": d["Average"], "max": d["Maximum"]}
            for d in pts[-5:]
        ],
    }


@tool
def describe_rds_instance(instance_id: str) -> dict:
    """
    Describe an RDS instance: engine, status, multi-AZ, storage.

    Args:
        instance_id: RDS DB instance identifier
    """
    response = _rds_client().describe_db_instances(DBInstanceIdentifier=instance_id)
    instances = response.get("DBInstances", [])
    if not instances:
        return {"error": f"RDS instance '{instance_id}' not found"}

    db = instances[0]
    return {
        "id": db["DBInstanceIdentifier"],
        "engine": f"{db['Engine']} {db['EngineVersion']}",
        "status": db["DBInstanceStatus"],
        "instance_class": db["DBInstanceClass"],
        "multi_az": db["MultiAZ"],
        "endpoint": db.get("Endpoint", {}).get("Address", ""),
        "port": db.get("Endpoint", {}).get("Port"),
        "storage_gb": db["AllocatedStorage"],
        "storage_type": db["StorageType"],
    }


@tool
def get_rds_metrics(instance_id: str, lookback_minutes: int = 30) -> dict:
    """
    Fetch key RDS performance metrics: CPU, connections, latency, free storage.

    Args:
        instance_id: RDS DB instance identifier
        lookback_minutes: look-back window in minutes
    """
    metrics = {
        "cpu_utilization_pct": _get_rds_metric(instance_id, "CPUUtilization", lookback_minutes),
        "database_connections": _get_rds_metric(instance_id, "DatabaseConnections", lookback_minutes),
        "freeable_memory_bytes": _get_rds_metric(instance_id, "FreeableMemory", lookback_minutes),
        "free_storage_bytes": _get_rds_metric(instance_id, "FreeStorageSpace", lookback_minutes),
        "read_latency_sec": _get_rds_metric(instance_id, "ReadLatency", lookback_minutes),
        "write_latency_sec": _get_rds_metric(instance_id, "WriteLatency", lookback_minutes),
    }
    return {"instance_id": instance_id, "window_minutes": lookback_minutes, "metrics": metrics}


@tool
def get_rds_events(instance_id: str, lookback_minutes: int = 60) -> dict:
    """
    List recent RDS events (failovers, reboots, maintenance, parameter changes).

    Args:
        instance_id: RDS DB instance identifier
        lookback_minutes: how far back to look
    """
    start = datetime.now(timezone.utc) - timedelta(minutes=lookback_minutes)
    response = _rds_client().describe_events(
        SourceIdentifier=instance_id,
        SourceType="db-instance",
        StartTime=start,
        MaxRecords=50,
    )
    events = response.get("Events", [])
    return {
        "instance_id": instance_id,
        "event_count": len(events),
        "events": [
            {
                "time": str(e["Date"]),
                "message": e["Message"],
                "categories": e.get("EventCategories", []),
            }
            for e in events
        ],
    }

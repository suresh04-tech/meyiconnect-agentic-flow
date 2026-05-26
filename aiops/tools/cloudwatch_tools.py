"""
CloudWatch tool functions.
These are plain Python functions wrapped later as LangChain tools.
"""

import boto3
from datetime import datetime, timedelta, timezone
from typing import Optional
from langchain_core.tools import tool


_cw = None
_logs = None


def _cloudwatch():
    global _cw
    if _cw is None:
        _cw = boto3.client("cloudwatch")
    return _cw


def _logs_client():
    global _logs
    if _logs is None:
        _logs = boto3.client("logs")
    return _logs


@tool
def get_metric_statistics(
    namespace: str,
    metric_name: str,
    dimensions: list[dict],
    period_seconds: int = 300,
    lookback_minutes: int = 30,
    stat: str = "Average",
) -> dict:
    """
    Fetch CloudWatch metric statistics for a given namespace and metric.
    Returns a list of datapoints with timestamps and values.

    Args:
        namespace: e.g. 'AWS/ApplicationELB'
        metric_name: e.g. 'HTTPCode_ELB_5XX_Count'
        dimensions: list of {'Name': ..., 'Value': ...}
        period_seconds: aggregation period in seconds
        lookback_minutes: how far back to look
        stat: Average | Sum | Maximum | Minimum | SampleCount
    """
    end = datetime.now(timezone.utc)
    start = end - timedelta(minutes=lookback_minutes)

    response = _cloudwatch().get_metric_statistics(
        Namespace=namespace,
        MetricName=metric_name,
        Dimensions=dimensions,
        StartTime=start,
        EndTime=end,
        Period=period_seconds,
        Statistics=[stat],
    )

    datapoints = sorted(response.get("Datapoints", []), key=lambda d: d["Timestamp"])
    return {
        "metric": f"{namespace}/{metric_name}",
        "stat": stat,
        "datapoints": [
            {"timestamp": str(dp["Timestamp"]), "value": dp[stat]}
            for dp in datapoints
        ],
        "latest_value": datapoints[-1][stat] if datapoints else None,
    }


@tool
def get_log_events(
    log_group: str,
    log_stream: Optional[str] = None,
    lookback_minutes: int = 30,
    filter_pattern: str = "",
    limit: int = 50,
) -> dict:
    """
    Fetch recent log events from a CloudWatch Log Group.
    Optionally filter by stream name or a filter pattern.

    Args:
        log_group: CloudWatch log group name
        log_stream: optional specific stream name
        lookback_minutes: window to search
        filter_pattern: CloudWatch filter pattern string
        limit: max number of events
    """
    end_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    start_ms = end_ms - lookback_minutes * 60 * 1000

    kwargs: dict = dict(
        logGroupName=log_group,
        startTime=start_ms,
        endTime=end_ms,
        filterPattern=filter_pattern,
        limit=limit,
    )
    if log_stream:
        kwargs["logStreamNames"] = [log_stream]

    response = _logs_client().filter_log_events(**kwargs)
    events = response.get("events", [])

    return {
        "log_group": log_group,
        "event_count": len(events),
        "events": [
            {
                "timestamp": str(datetime.fromtimestamp(e["timestamp"] / 1000, tz=timezone.utc)),
                "message": e["message"].strip(),
            }
            for e in events
        ],
    }


@tool
def query_logs_insights(
    log_groups: list[str],
    query: str,
    lookback_minutes: int = 30,
    limit: int = 50,
) -> dict:
    """
    Run a CloudWatch Logs Insights query across one or more log groups.

    Example query:
        'fields @timestamp, @message | filter @message like /ERROR/ | sort @timestamp desc | limit 20'

    Args:
        log_groups: list of log group names
        query: Logs Insights query string
        lookback_minutes: time window
        limit: max rows returned
    """
    import time

    end = int(datetime.now(timezone.utc).timestamp())
    start = end - lookback_minutes * 60

    client = _logs_client()
    response = client.start_query(
        logGroupNames=log_groups,
        startTime=start,
        endTime=end,
        queryString=query,
        limit=limit,
    )
    query_id = response["queryId"]

    # Poll until complete (max 30s)
    for _ in range(30):
        time.sleep(1)
        result = client.get_query_results(queryId=query_id)
        if result["status"] in ("Complete", "Failed", "Cancelled"):
            break

    rows = result.get("results", [])
    return {
        "query": query,
        "status": result["status"],
        "row_count": len(rows),
        "results": [
            {field["field"]: field["value"] for field in row}
            for row in rows
        ],
    }


@tool
def list_cloudwatch_alarms(service_filter: str = "") -> dict:
    """
    List CloudWatch alarms, optionally filtered by a name substring.

    Args:
        service_filter: substring to match against alarm names
    """
    response = _cloudwatch().describe_alarms(AlarmTypes=["MetricAlarm"])
    alarms = response.get("MetricAlarms", [])

    if service_filter:
        alarms = [a for a in alarms if service_filter.lower() in a["AlarmName"].lower()]

    return {
        "total": len(alarms),
        "alarms": [
            {
                "name": a["AlarmName"],
                "state": a["StateValue"],
                "reason": a.get("StateReason", ""),
                "metric": f"{a.get('Namespace','')}/{a.get('MetricName','')}",
            }
            for a in alarms
        ],
    }

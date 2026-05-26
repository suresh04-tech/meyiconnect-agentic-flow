"""ALB / ELBv2 tool functions."""

import boto3
from langchain_core.tools import tool

_elb = None


def _client():
    global _elb
    if _elb is None:
        _elb = boto3.client("elbv2")
    return _elb


@tool
def get_target_health(target_group_arn: str) -> dict:
    """
    Get health status of all registered targets in an ALB target group.

    Args:
        target_group_arn: ARN of the target group
    """
    response = _client().describe_target_health(TargetGroupArn=target_group_arn)
    targets = response.get("TargetHealthDescriptions", [])

    healthy = [t for t in targets if t["TargetHealth"]["State"] == "healthy"]
    unhealthy = [t for t in targets if t["TargetHealth"]["State"] != "healthy"]

    return {
        "target_group": target_group_arn.split(":")[-1],
        "total": len(targets),
        "healthy_count": len(healthy),
        "unhealthy_count": len(unhealthy),
        "targets": [
            {
                "id": t["Target"]["Id"],
                "port": t["Target"].get("Port"),
                "state": t["TargetHealth"]["State"],
                "reason": t["TargetHealth"].get("Reason", ""),
                "description": t["TargetHealth"].get("Description", ""),
            }
            for t in targets
        ],
    }


@tool
def describe_load_balancer(load_balancer_arn_or_name: str) -> dict:
    """
    Describe an ALB: state, DNS name, scheme.

    Args:
        load_balancer_arn_or_name: ARN or name of the load balancer
    """
    kwargs = {}
    if load_balancer_arn_or_name.startswith("arn:"):
        kwargs["LoadBalancerArns"] = [load_balancer_arn_or_name]
    else:
        kwargs["Names"] = [load_balancer_arn_or_name]

    response = _client().describe_load_balancers(**kwargs)
    lbs = response.get("LoadBalancers", [])
    if not lbs:
        return {"error": f"Load balancer '{load_balancer_arn_or_name}' not found"}

    lb = lbs[0]
    return {
        "name": lb["LoadBalancerName"],
        "dns_name": lb["DNSName"],
        "state": lb["State"]["Code"],
        "scheme": lb["Scheme"],
        "type": lb["Type"],
        "vpc_id": lb.get("VpcId", ""),
        "created_time": str(lb.get("CreatedTime", "")),
    }


@tool
def list_target_groups_for_alb(load_balancer_arn: str) -> dict:
    """
    List all target groups attached to an ALB.

    Args:
        load_balancer_arn: ARN of the load balancer
    """
    response = _client().describe_target_groups(LoadBalancerArn=load_balancer_arn)
    tgs = response.get("TargetGroups", [])

    return {
        "load_balancer_arn": load_balancer_arn,
        "target_group_count": len(tgs),
        "target_groups": [
            {
                "arn": tg["TargetGroupArn"],
                "name": tg["TargetGroupName"],
                "protocol": tg["Protocol"],
                "port": tg["Port"],
                "healthy_threshold": tg["HealthyThresholdCount"],
                "unhealthy_threshold": tg["UnhealthyThresholdCount"],
                "health_check_path": tg.get("HealthCheckPath", ""),
                "health_check_interval": tg.get("HealthCheckIntervalSeconds"),
            }
            for tg in tgs
        ],
    }


@tool
def get_alb_5xx_rate(alb_arn_suffix: str, lookback_minutes: int = 30) -> dict:
    """
    Get 5XX error count and request count from ALB CloudWatch metrics.

    Args:
        alb_arn_suffix: the 'app/name/id' portion of the ALB ARN
        lookback_minutes: time window to query
    """
    from datetime import datetime, timedelta, timezone
    import boto3 as _boto3

    cw = _boto3.client("cloudwatch")
    end = datetime.now(timezone.utc)
    start = end - timedelta(minutes=lookback_minutes)

    def _stat(metric_name: str) -> list:
        r = cw.get_metric_statistics(
            Namespace="AWS/ApplicationELB",
            MetricName=metric_name,
            Dimensions=[{"Name": "LoadBalancer", "Value": alb_arn_suffix}],
            StartTime=start,
            EndTime=end,
            Period=300,
            Statistics=["Sum"],
        )
        return sorted(r.get("Datapoints", []), key=lambda d: d["Timestamp"])

    errors = _stat("HTTPCode_ELB_5XX_Count")
    requests = _stat("RequestCount")

    total_errors = sum(d["Sum"] for d in errors)
    total_requests = sum(d["Sum"] for d in requests)
    error_rate = (total_errors / total_requests * 100) if total_requests else 0

    return {
        "alb": alb_arn_suffix,
        "window_minutes": lookback_minutes,
        "total_5xx_errors": total_errors,
        "total_requests": total_requests,
        "error_rate_pct": round(error_rate, 2),
        "recent_5xx_datapoints": [
            {"timestamp": str(d["Timestamp"]), "count": d["Sum"]} for d in errors[-5:]
        ],
    }

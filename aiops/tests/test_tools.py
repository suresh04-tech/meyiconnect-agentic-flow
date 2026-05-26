"""
Unit tests for AWS tool functions.
Uses moto to mock AWS services — no real AWS calls needed.

Install: pip install moto[ecs,elbv2,cloudwatch,logs,rds,s3]
Run: pytest tests/test_tools.py -v
"""

import pytest
import json
from unittest.mock import MagicMock, patch


class TestCloudWatchTools:
    """Test CloudWatch tool functions with mocked boto3."""

    @patch("tools.cloudwatch_tools._cloudwatch")
    def test_get_metric_statistics_returns_datapoints(self, mock_cw_fn):
        mock_cw = MagicMock()
        mock_cw_fn.return_value = mock_cw
        mock_cw.get_metric_statistics.return_value = {
            "Datapoints": [
                {"Timestamp": "2024-01-15T14:00:00Z", "Average": 42.5, "Unit": "Count"}
            ]
        }

        from tools.cloudwatch_tools import get_metric_statistics
        result = get_metric_statistics.invoke({
            "namespace": "AWS/ApplicationELB",
            "metric_name": "HTTPCode_ELB_5XX_Count",
            "dimensions": [{"Name": "LoadBalancer", "Value": "app/my-alb/abc"}],
        })

        assert result["latest_value"] == 42.5
        assert len(result["datapoints"]) == 1

    @patch("tools.cloudwatch_tools._logs_client")
    def test_get_log_events_returns_events(self, mock_logs_fn):
        mock_logs = MagicMock()
        mock_logs_fn.return_value = mock_logs
        mock_logs.filter_log_events.return_value = {
            "events": [
                {"timestamp": 1705327200000, "message": "ERROR: DB connection timeout"},
                {"timestamp": 1705327260000, "message": "ERROR: health check failed"},
            ]
        }

        from tools.cloudwatch_tools import get_log_events
        result = get_log_events.invoke({
            "log_group": "/ecs/my-service",
            "filter_pattern": "ERROR",
        })

        assert result["event_count"] == 2
        assert "DB connection timeout" in result["events"][0]["message"]


class TestECSTools:
    """Test ECS tool functions."""

    @patch("tools.ecs_tools._client")
    def test_describe_ecs_service_healthy(self, mock_client_fn):
        mock_ecs = MagicMock()
        mock_client_fn.return_value = mock_ecs
        mock_ecs.describe_services.return_value = {
            "services": [{
                "serviceName": "frontend-service",
                "status": "ACTIVE",
                "desiredCount": 3,
                "runningCount": 3,
                "pendingCount": 0,
                "taskDefinition": "arn:aws:ecs:us-east-1:123:task-definition/frontend:42",
                "deployments": [],
                "events": [],
            }]
        }

        from tools.ecs_tools import describe_ecs_service
        result = describe_ecs_service.invoke({
            "cluster": "prod-cluster",
            "service": "frontend-service",
        })

        assert result["running_count"] == 3
        assert result["desired_count"] == 3
        assert result["status"] == "ACTIVE"

    @patch("tools.ecs_tools._client")
    def test_describe_ecs_service_unhealthy(self, mock_client_fn):
        mock_ecs = MagicMock()
        mock_client_fn.return_value = mock_ecs
        mock_ecs.describe_services.return_value = {
            "services": [{
                "serviceName": "frontend-service",
                "status": "ACTIVE",
                "desiredCount": 3,
                "runningCount": 1,
                "pendingCount": 2,
                "taskDefinition": "arn:aws:ecs:us-east-1:123:task-definition/frontend:43",
                "deployments": [
                    {"id": "ecs-svc-1", "status": "PRIMARY", "desiredCount": 3,
                     "runningCount": 1, "createdAt": "2024-01-15T14:30:00Z",
                     "updatedAt": "2024-01-15T14:32:00Z"},
                ],
                "events": [{"message": "service frontend-service was unable to place a task"}],
            }]
        }

        from tools.ecs_tools import describe_ecs_service
        result = describe_ecs_service.invoke({
            "cluster": "prod-cluster",
            "service": "frontend-service",
        })

        assert result["running_count"] < result["desired_count"]
        assert len(result["deployments"]) == 1


class TestALBTools:
    """Test ALB tool functions."""

    @patch("tools.alb_tools._client")
    def test_get_target_health_with_unhealthy(self, mock_client_fn):
        mock_elb = MagicMock()
        mock_client_fn.return_value = mock_elb
        mock_elb.describe_target_health.return_value = {
            "TargetHealthDescriptions": [
                {"Target": {"Id": "10.0.1.100", "Port": 8080},
                 "TargetHealth": {"State": "healthy", "Reason": ""}},
                {"Target": {"Id": "10.0.1.101", "Port": 8080},
                 "TargetHealth": {"State": "unhealthy", "Reason": "Target.FailedHealthChecks",
                                  "Description": "Health checks failed"}},
                {"Target": {"Id": "10.0.1.102", "Port": 8080},
                 "TargetHealth": {"State": "unhealthy", "Reason": "Target.FailedHealthChecks",
                                  "Description": "Health checks failed"}},
            ]
        }

        from tools.alb_tools import get_target_health
        result = get_target_health.invoke({
            "target_group_arn": "arn:aws:elasticloadbalancing:us-east-1:123:targetgroup/my-tg/xyz"
        })

        assert result["healthy_count"] == 1
        assert result["unhealthy_count"] == 2
        assert result["total"] == 3


class TestRDSTools:
    """Test RDS tool functions."""

    @patch("tools.rds_tools._rds_client")
    def test_describe_rds_instance(self, mock_rds_fn):
        mock_rds = MagicMock()
        mock_rds_fn.return_value = mock_rds
        mock_rds.describe_db_instances.return_value = {
            "DBInstances": [{
                "DBInstanceIdentifier": "prod-postgres-01",
                "Engine": "postgres",
                "EngineVersion": "15.4",
                "DBInstanceStatus": "available",
                "DBInstanceClass": "db.t3.medium",
                "MultiAZ": True,
                "Endpoint": {"Address": "prod-postgres-01.abc.us-east-1.rds.amazonaws.com", "Port": 5432},
                "AllocatedStorage": 100,
                "StorageType": "gp3",
            }]
        }

        from tools.rds_tools import describe_rds_instance
        result = describe_rds_instance.invoke({"instance_id": "prod-postgres-01"})

        assert result["status"] == "available"
        assert result["multi_az"] is True

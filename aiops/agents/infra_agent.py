"""Infrastructure Investigation Agent."""

from agents.base import create_agent
from prompts.templates import INFRA_AGENT_PROMPT
from tools.alb_tools import get_target_health, describe_load_balancer, list_target_groups_for_alb, get_alb_5xx_rate
from tools.ecs_tools import describe_ecs_service, list_ecs_tasks, describe_scaling_activities, get_task_stopped_reasons
from tools.rds_tools import describe_rds_instance, get_rds_metrics, get_rds_events
from tools.cloudtrail_tools import get_recent_deployments

INFRA_TOOLS = [
    get_target_health,
    describe_load_balancer,
    list_target_groups_for_alb,
    get_alb_5xx_rate,
    describe_ecs_service,
    list_ecs_tasks,
    describe_scaling_activities,
    get_task_stopped_reasons,
    describe_rds_instance,
    get_rds_metrics,
    get_rds_events,
    get_recent_deployments,
]


def build_infra_agent():
    return create_agent(system_prompt=INFRA_AGENT_PROMPT, tools=INFRA_TOOLS)

"""Log Investigation Agent."""

from agents.base import create_agent
from prompts.templates import LOG_AGENT_PROMPT
from tools.cloudwatch_tools import get_log_events, query_logs_insights, list_cloudwatch_alarms

LOG_TOOLS = [
    get_log_events,
    query_logs_insights,
    list_cloudwatch_alarms,
]


def build_log_agent():
    return create_agent(system_prompt=LOG_AGENT_PROMPT, tools=LOG_TOOLS)

"""Remediation Agent — suggests (does not execute) fix actions."""

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.templates import REMEDIATION_AGENT_PROMPT
from config import get_settings
import json

settings = get_settings()


def run_remediation_agent(rca: dict, incident_context: dict) -> dict:
    """
    Suggest remediation steps based on RCA findings.
    Returns structured remediation plan.
    """
    llm = ChatOpenAI(
        model=settings.openai_model,
        temperature=0.0,
        api_key=settings.openai_api_key,
    )

    user_message = f"""
Incident Context:
{json.dumps(incident_context, indent=2)}

RCA Report:
Root Cause: {rca.get('root_cause')}
Affected Components: {rca.get('affected_components')}
Causal Chain: {rca.get('causal_chain')}

Generate specific remediation steps as JSON.
"""

    messages = [
        SystemMessage(content=REMEDIATION_AGENT_PROMPT),
        HumanMessage(content=user_message),
    ]

    response = llm.invoke(messages)
    content = response.content.strip()

    try:
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        return json.loads(content)
    except json.JSONDecodeError:
        return {
            "immediate_actions": [{"step": 1, "action": content, "command": "", "expected_outcome": "", "rollback": ""}],
            "follow_up_actions": [],
            "monitoring_after_fix": [],
            "prevention": [],
        }

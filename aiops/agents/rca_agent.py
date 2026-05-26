"""RCA Agent — produces the final root cause analysis report."""

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.templates import RCA_AGENT_PROMPT
from config import get_settings
import json

settings = get_settings()


def run_rca_agent(
    incident_context: dict,
    infra_findings: str,
    log_findings: str,
    correlation: dict,
) -> dict:
    """
    Generate the final RCA report.
    Returns a dict with root_cause, causal_chain, remediation_steps, confidence.
    """
    llm = ChatOpenAI(
        model=settings.openai_model,
        temperature=0.0,
        api_key=settings.openai_api_key,
    )

    user_message = f"""
Incident Context:
{json.dumps(incident_context, indent=2)}

Infrastructure Findings:
{infra_findings}

Log Findings:
{log_findings}

Correlation Analysis:
{json.dumps(correlation, indent=2)}

Generate a comprehensive RCA report. Return as JSON with keys:
- root_cause (string)
- causal_chain (list of strings)
- affected_components (list of strings)
- remediation_steps (list of strings)
- confidence_score (float 0-1)
- timeline (list of objects with 'time' and 'event')
"""

    messages = [
        SystemMessage(content=RCA_AGENT_PROMPT),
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
            "root_cause": content,
            "causal_chain": correlation.get("causal_chain", []),
            "affected_components": [],
            "remediation_steps": [],
            "confidence_score": correlation.get("confidence", 0.5),
            "timeline": [],
        }

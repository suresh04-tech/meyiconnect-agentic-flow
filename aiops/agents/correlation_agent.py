"""Correlation Agent — synthesises findings from infra and log agents."""

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from prompts.templates import CORRELATION_AGENT_PROMPT
from config import get_settings
import json

settings = get_settings()


def run_correlation_agent(infra_findings: str, log_findings: str, incident_context: dict) -> dict:
    """
    Run the correlation agent with infra + log findings.
    Returns a structured correlation dict.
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

Correlate these findings and identify the root cause with confidence score.
Return your answer as valid JSON only.
"""

    messages = [
        SystemMessage(content=CORRELATION_AGENT_PROMPT),
        HumanMessage(content=user_message),
    ]

    response = llm.invoke(messages)
    content = response.content.strip()

    # Parse JSON response
    try:
        # Strip markdown fences if present
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        return json.loads(content)
    except json.JSONDecodeError:
        return {
            "causal_chain": [],
            "root_cause_hypothesis": content,
            "confidence": 0.5,
            "supporting_evidence": [],
            "ruled_out": [],
        }

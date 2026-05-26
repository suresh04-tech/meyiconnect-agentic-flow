"""
LangGraph multi-agent investigation workflow.

State machine:
  START → supervisor → infra_agent → log_agent → correlation → rca → remediation → END

The shared AgentState is passed through every node and updated in place.
"""

from __future__ import annotations

import uuid
from typing import TypedDict, Annotated, Optional
import operator

from langgraph.graph import StateGraph, START, END
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from agents.infra_agent import build_infra_agent
from agents.log_agent import build_log_agent
from agents.correlation_agent import run_correlation_agent
from agents.rca_agent import run_rca_agent
from agents.remediation_agent import run_remediation_agent
from db import models
from prompts.templates import SUPERVISOR_PROMPT
from config import get_settings
import json

settings = get_settings()


# ── Shared state ──────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    incident_id: str
    incident_context: dict          # Raw alarm + metadata
    infra_findings: str             # Free-text from InfraAgent
    log_findings: str               # Free-text from LogAgent
    correlation: dict               # Structured correlation result
    rca: dict                       # Final RCA report
    remediation: dict               # Remediation plan
    errors: Annotated[list[str], operator.add]


# ── Node functions ─────────────────────────────────────────────────────────────

def supervisor_node(state: AgentState) -> AgentState:
    """Parse the alarm and create initial investigation plan."""
    print(f"\n[Supervisor] Starting investigation for incident {state['incident_id']}")

    llm = ChatOpenAI(model=settings.openai_model, temperature=0.0, api_key=settings.openai_api_key)
    messages = [
        SystemMessage(content=SUPERVISOR_PROMPT),
        HumanMessage(content=f"New alarm received:\n{json.dumps(state['incident_context'], indent=2)}"),
    ]
    response = llm.invoke(messages)

    models.log_step(
        incident_id=state["incident_id"],
        agent_name="SupervisorAgent",
        action="alarm_analysis",
        result=response.content,
    )
    print(f"[Supervisor] Plan: {response.content[:200]}...")
    return state


def infra_agent_node(state: AgentState) -> AgentState:
    """Run the infrastructure investigation agent."""
    print(f"\n[InfraAgent] Inspecting AWS infrastructure...")

    ctx = state["incident_context"]
    query = (
        f"Investigate the following incident on AWS:\n"
        f"Alert: {ctx.get('alarm_name', 'Unknown alarm')}\n"
        f"Service: {ctx.get('service', 'Unknown')}\n"
        f"Region: {ctx.get('region', settings.aws_default_region)}\n"
        f"ALB Name: {ctx.get('alb_name', '')}\n"
        f"ECS Cluster: {ctx.get('ecs_cluster', '')}\n"
        f"ECS Service: {ctx.get('ecs_service', '')}\n"
        f"Target Group ARN: {ctx.get('target_group_arn', '')}\n"
        f"RDS Instance: {ctx.get('rds_instance', '')}\n\n"
        f"Use all available tools to find the root cause."
    )

    try:
        agent = build_infra_agent()
        result = agent.invoke({"input": query})
        findings = result.get("output", "No findings")

        models.log_step(
            incident_id=state["incident_id"],
            agent_name="InfraAgent",
            action="infrastructure_investigation",
            result=findings,
        )
        print(f"[InfraAgent] Complete. Findings length: {len(findings)} chars")
        return {**state, "infra_findings": findings}

    except Exception as e:
        err = f"InfraAgent error: {e}"
        print(f"[InfraAgent] ERROR: {e}")
        return {**state, "infra_findings": err, "errors": [err]}


def log_agent_node(state: AgentState) -> AgentState:
    """Run the log investigation agent."""
    print(f"\n[LogAgent] Analyzing CloudWatch logs...")

    ctx = state["incident_context"]
    log_groups = ctx.get("log_groups", [])
    if not log_groups:
        return {**state, "log_findings": "No log groups specified in incident context."}

    query = (
        f"Analyze logs for incident:\n"
        f"Alert: {ctx.get('alarm_name', 'Unknown alarm')}\n"
        f"Log Groups: {', '.join(log_groups)}\n"
        f"Look for errors, timeouts, exceptions in the last 30 minutes.\n"
        f"Use query_logs_insights with appropriate queries."
    )

    try:
        agent = build_log_agent()
        result = agent.invoke({"input": query})
        findings = result.get("output", "No log findings")

        models.log_step(
            incident_id=state["incident_id"],
            agent_name="LogAgent",
            action="log_investigation",
            result=findings,
        )
        print(f"[LogAgent] Complete. Findings length: {len(findings)} chars")
        return {**state, "log_findings": findings}

    except Exception as e:
        err = f"LogAgent error: {e}"
        print(f"[LogAgent] ERROR: {e}")
        return {**state, "log_findings": err, "errors": [err]}


def correlation_node(state: AgentState) -> AgentState:
    """Correlate infra and log findings."""
    print(f"\n[CorrelationAgent] Correlating evidence...")

    correlation = run_correlation_agent(
        infra_findings=state["infra_findings"],
        log_findings=state["log_findings"],
        incident_context=state["incident_context"],
    )

    models.log_step(
        incident_id=state["incident_id"],
        agent_name="CorrelationAgent",
        action="evidence_correlation",
        result=json.dumps(correlation),
        confidence=correlation.get("confidence", 0.0),
    )

    # Save as findings
    for evidence in correlation.get("supporting_evidence", []):
        models.save_finding(
            incident_id=state["incident_id"],
            finding_type="correlation",
            component="multiple",
            details=evidence,
            confidence=correlation.get("confidence", 0.0),
        )

    print(f"[CorrelationAgent] Confidence: {correlation.get('confidence', 0):.0%}")
    return {**state, "correlation": correlation}


def rca_node(state: AgentState) -> AgentState:
    """Generate root cause analysis report."""
    print(f"\n[RCAAgent] Generating RCA report...")

    rca = run_rca_agent(
        incident_context=state["incident_context"],
        infra_findings=state["infra_findings"],
        log_findings=state["log_findings"],
        correlation=state["correlation"],
    )

    models.save_rca(
        incident_id=state["incident_id"],
        root_cause=rca.get("root_cause", "Unknown"),
        timeline=rca.get("timeline", []),
        affected_components=rca.get("affected_components", []),
        remediation_steps=rca.get("remediation_steps", []),
        confidence=rca.get("confidence_score", 0.0),
    )
    models.update_incident_status(state["incident_id"], "rca_complete")
    print(f"[RCAAgent] Root cause: {rca.get('root_cause', '')[:100]}...")
    return {**state, "rca": rca}


def remediation_node(state: AgentState) -> AgentState:
    """Suggest remediation steps."""
    print(f"\n[RemediationAgent] Building remediation plan...")

    remediation = run_remediation_agent(
        rca=state["rca"],
        incident_context=state["incident_context"],
    )

    models.log_step(
        incident_id=state["incident_id"],
        agent_name="RemediationAgent",
        action="remediation_planning",
        result=json.dumps(remediation),
    )
    models.update_incident_status(state["incident_id"], "remediation_ready")
    print(f"[RemediationAgent] Generated {len(remediation.get('immediate_actions', []))} immediate actions")
    return {**state, "remediation": remediation}


# ── Build graph ───────────────────────────────────────────────────────────────

def build_investigation_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("supervisor", supervisor_node)
    graph.add_node("infra_agent", infra_agent_node)
    graph.add_node("log_agent", log_agent_node)
    graph.add_node("correlation", correlation_node)
    graph.add_node("rca", rca_node)
    graph.add_node("remediation", remediation_node)

    graph.add_edge(START, "supervisor")
    graph.add_edge("supervisor", "infra_agent")
    graph.add_edge("supervisor", "log_agent")        # Runs in parallel with infra
    graph.add_edge("infra_agent", "correlation")
    graph.add_edge("log_agent", "correlation")
    graph.add_edge("correlation", "rca")
    graph.add_edge("rca", "remediation")
    graph.add_edge("remediation", END)

    return graph.compile()


# ── Entry point ───────────────────────────────────────────────────────────────

def run_investigation(alarm: dict) -> dict:
    """
    Run a full investigation for a CloudWatch alarm.

    Args:
        alarm: dict with keys like alarm_name, service, alb_name, ecs_cluster,
               ecs_service, target_group_arn, rds_instance, log_groups, region

    Returns:
        Final AgentState with rca and remediation populated.
    """
    incident_id = alarm.get("incident_id") or f"INC-{uuid.uuid4().hex[:8].upper()}"

    # Persist incident
    models.create_incident(
        incident_id=incident_id,
        service_name=alarm.get("service", "unknown"),
        alert_type=alarm.get("alarm_name", "unknown"),
        severity=alarm.get("severity", "medium"),
        region=alarm.get("region", settings.aws_default_region),
        raw_alarm=alarm,
    )

    initial_state: AgentState = {
        "incident_id": incident_id,
        "incident_context": alarm,
        "infra_findings": "",
        "log_findings": "",
        "correlation": {},
        "rca": {},
        "remediation": {},
        "errors": [],
    }

    graph = build_investigation_graph()
    final_state = graph.invoke(initial_state)

    print(f"\n✅ Investigation complete for {incident_id}")
    return final_state

"""API routes for the AIOps platform."""

import asyncio
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
from db import models
from workflows.investigation_graph import run_investigation

router = APIRouter()


# ── Request / Response models ─────────────────────────────────────────────────

class AlarmPayload(BaseModel):
    alarm_name: str
    service: str
    severity: str = "medium"
    region: str = "us-east-1"
    alb_name: Optional[str] = None
    alb_arn_suffix: Optional[str] = None
    target_group_arn: Optional[str] = None
    ecs_cluster: Optional[str] = None
    ecs_service: Optional[str] = None
    rds_instance: Optional[str] = None
    log_groups: list[str] = []
    incident_id: Optional[str] = None


# ── Background investigation runner ───────────────────────────────────────────

def _run_bg(alarm: dict):
    """Run investigation synchronously in background thread."""
    run_investigation(alarm)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/incidents", status_code=202)
def trigger_investigation(payload: AlarmPayload, background_tasks: BackgroundTasks):
    """
    Trigger an async incident investigation.
    The investigation runs in the background; poll /incidents/{id} for status.
    """
    alarm = payload.model_dump()

    # Create incident record immediately so the caller gets an incident_id
    import uuid
    incident_id = alarm.get("incident_id") or f"INC-{uuid.uuid4().hex[:8].upper()}"
    alarm["incident_id"] = incident_id

    models.create_incident(
        incident_id=incident_id,
        service_name=alarm["service"],
        alert_type=alarm["alarm_name"],
        severity=alarm["severity"],
        region=alarm["region"],
        raw_alarm=alarm,
    )

    background_tasks.add_task(_run_bg, alarm)

    return {
        "incident_id": incident_id,
        "status": "investigating",
        "message": "Investigation started. Poll /incidents/{incident_id} for updates.",
    }


@router.get("/incidents")
def list_incidents(limit: int = 20):
    """List recent incidents."""
    return {"incidents": models.list_incidents(limit=limit)}


@router.get("/incidents/{incident_id}")
def get_incident(incident_id: str):
    """Get incident details and current status."""
    incident = models.get_incident(incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    steps = models.get_steps(incident_id)
    findings = models.get_findings(incident_id)
    return {
        "incident": incident,
        "investigation_steps": steps,
        "findings": findings,
    }


@router.get("/incidents/{incident_id}/rca")
def get_rca(incident_id: str):
    """Get the RCA report for an incident."""
    incident = models.get_incident(incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")

    rca = models.get_rca(incident_id)
    if not rca:
        return {
            "incident_id": incident_id,
            "status": incident["status"],
            "message": "RCA not yet available — investigation may still be in progress.",
        }
    return {"incident_id": incident_id, "rca": rca}


@router.post("/incidents/{incident_id}/remediation/approve")
def approve_remediation(incident_id: str, step_number: int):
    """
    (Stub) Approve a specific remediation step for execution.
    Phase 5 feature — returns placeholder for now.
    """
    return {
        "incident_id": incident_id,
        "step": step_number,
        "status": "approval_recorded",
        "message": "Auto-execution is a Phase 5 feature. Manual execution required.",
    }

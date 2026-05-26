import json
from datetime import datetime
from typing import Any, Optional
from db.connection import db_cursor


# ── Incidents ─────────────────────────────────────────────────────────────────

def create_incident(incident_id: str, service_name: str, alert_type: str,
                    severity: str, region: str, raw_alarm: dict) -> dict:
    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO incidents (incident_id, service_name, alert_type,
                                   severity, region, raw_alarm)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (incident_id) DO NOTHING
            RETURNING *
            """,
            (incident_id, service_name, alert_type, severity, region,
             json.dumps(raw_alarm)),
        )
        return dict(cur.fetchone() or {})


def get_incident(incident_id: str) -> Optional[dict]:
    with db_cursor() as cur:
        cur.execute("SELECT * FROM incidents WHERE incident_id = %s", (incident_id,))
        row = cur.fetchone()
        return dict(row) if row else None


def update_incident_status(incident_id: str, status: str):
    with db_cursor() as cur:
        cur.execute(
            "UPDATE incidents SET status=%s, updated_at=NOW() WHERE incident_id=%s",
            (status, incident_id),
        )


def list_incidents(limit: int = 50) -> list[dict]:
    with db_cursor() as cur:
        cur.execute("SELECT * FROM incidents ORDER BY created_at DESC LIMIT %s", (limit,))
        return [dict(r) for r in cur.fetchall()]


# ── Investigation steps ───────────────────────────────────────────────────────

def log_step(incident_id: str, agent_name: str, action: str,
             tool_called: str = None, tool_input: dict = None,
             result: str = None, confidence: float = None):
    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO investigation_steps
                (incident_id, agent_name, action, tool_called, tool_input, result, confidence)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (incident_id, agent_name, action, tool_called,
             json.dumps(tool_input) if tool_input else None,
             result, confidence),
        )


def get_steps(incident_id: str) -> list[dict]:
    with db_cursor() as cur:
        cur.execute(
            "SELECT * FROM investigation_steps WHERE incident_id=%s ORDER BY created_at",
            (incident_id,),
        )
        return [dict(r) for r in cur.fetchall()]


# ── Findings ──────────────────────────────────────────────────────────────────

def save_finding(incident_id: str, finding_type: str, component: str,
                 details: str, severity: str = "medium", confidence: float = 0.0):
    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO findings
                (incident_id, finding_type, component, details, severity, confidence_score)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (incident_id, finding_type, component, details, severity, confidence),
        )


def get_findings(incident_id: str) -> list[dict]:
    with db_cursor() as cur:
        cur.execute(
            "SELECT * FROM findings WHERE incident_id=%s ORDER BY confidence_score DESC",
            (incident_id,),
        )
        return [dict(r) for r in cur.fetchall()]


# ── RCA Reports ───────────────────────────────────────────────────────────────

def save_rca(incident_id: str, root_cause: str, timeline: list,
             affected_components: list, remediation_steps: list,
             confidence: float = 0.0):
    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO rca_reports
                (incident_id, root_cause, timeline, affected_components,
                 remediation_steps, confidence_score)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (incident_id) DO UPDATE
                SET root_cause=EXCLUDED.root_cause,
                    timeline=EXCLUDED.timeline,
                    affected_components=EXCLUDED.affected_components,
                    remediation_steps=EXCLUDED.remediation_steps,
                    confidence_score=EXCLUDED.confidence_score
            """,
            (incident_id, root_cause, json.dumps(timeline),
             affected_components, remediation_steps, confidence),
        )


def get_rca(incident_id: str) -> Optional[dict]:
    with db_cursor() as cur:
        cur.execute("SELECT * FROM rca_reports WHERE incident_id=%s", (incident_id,))
        row = cur.fetchone()
        return dict(row) if row else None

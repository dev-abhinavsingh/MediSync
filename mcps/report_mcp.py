import sys
import os
import json
from mcp.server.fastmcp import FastMCP
from sqlmodel import Session, create_engine, select

# Adjust path to import models
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.models.models import (
    Patient, Bed, Room, MedicineReservation, LabTest, AuditLog, Workflow, Appointment
)

DATABASE_URL = "sqlite:///c:/Users/Abhinav Singh/OneDrive/Desktop/medisync/medisync.db"
engine = create_engine(DATABASE_URL)

mcp = FastMCP("ReportingSystem")

@mcp.tool()
def generate_daily_report(date_iso: str) -> str:
    """Generate a daily operations report containing patient admissions, bed allocation, and clinic statistics."""
    with Session(engine) as session:
        # Check active workflows
        workflows = session.exec(select(Workflow)).all()
        patients = session.exec(select(Patient)).all()
        appointments = session.exec(select(Appointment)).all()
        beds_total = len(session.exec(select(Bed)).all())
        beds_occ = len(session.exec(select(Bed).where(Bed.status == "Occupied")).all())
        
        report = []
        report.append(f"# Medisync Operations Report - Date: {date_iso}")
        report.append("---")
        report.append("## Resource Utilization Summary")
        report.append(f"- **Total Hospital Bed Occupancy**: {beds_occ} / {beds_total} beds ({round((beds_occ / beds_total) * 100, 1) if beds_total > 0 else 0}%)")
        report.append(f"- **Total Scheduled Appointments**: {len(appointments)}")
        report.append(f"- **Total Active Patient Files**: {len(patients)}")
        report.append("")
        report.append("## Admissions & Active Workflows")
        if not workflows:
            report.append("No active patient workflows logged today.")
        else:
            for wf in workflows:
                pat = next((p for p in patients if p.id == wf.patient_id), None)
                pat_name = f"{pat.first_name} {pat.last_name}" if pat else "Unknown"
                report.append(f"- **Workflow ID {wf.id}** ({wf.workflow_type}): Patient **{pat_name}** | Status: **{wf.status}**")
                
        return "\n".join(report)

@mcp.tool()
def export_audit_log(workflow_id: str) -> str:
    """Compile and export the complete audit trail and execution timestamps for a given patient workflow ID."""
    with Session(engine) as session:
        logs = session.exec(
            select(AuditLog).where(AuditLog.workflow_id == workflow_id).order_by(AuditLog.timestamp.asc())
        ).all()
        
        if not logs:
            return f"No audit records found for workflow ID: '{workflow_id}'"
            
        report = []
        report.append(f"# Workflow Audit Log: {workflow_id}")
        report.append(f"Generated at: {datetime.utcnow().isoformat()}")
        report.append("---")
        report.append("| Timestamp (UTC) | Actor | Action Type | Description |")
        report.append("| :--- | :--- | :--- | :--- |")
        
        for log in logs:
            report.append(f"| {log.timestamp} | {log.actor} | {log.action_type} | {log.description} |")
            
        return "\n".join(report)

if __name__ == "__main__":
    from datetime import datetime
    mcp.run(transport="stdio")

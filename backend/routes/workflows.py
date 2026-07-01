import json
import uuid
from datetime import datetime, date
from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status
from pydantic import BaseModel
from sqlmodel import Session, select
from backend.database import get_session
from backend.models.models import (
    Patient, Workflow, AgentTask, AuditLog, Notification, Staff, Bed, Doctor, MedicineReservation, LabTest, BedAllocation
)
from backend.routes.auth import get_current_user

router = APIRouter(prefix="/api/workflows", tags=["Workflows"])

# Models
class TriageVitals(BaseModel):
    systolic_bp: int
    diastolic_bp: int
    heart_rate: int
    respiratory_rate: int
    spo2: int
    temperature: float

class PatientRegisterRequest(BaseModel):
    first_name: str
    last_name: str
    date_of_birth: date
    gender: str
    phone_number: Optional[str] = None
    emergency_contact: Optional[str] = None
    emergency_phone: Optional[str] = None
    medical_history: Optional[str] = None
    symptoms: str
    vitals: TriageVitals

@router.get("", response_model=list[Workflow])
def get_workflows(
    current_user: Staff = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    query = select(Workflow).order_by(Workflow.started_at.desc())
    return session.exec(query).all()

@router.get("/{workflow_id}")
def get_workflow_detail(
    workflow_id: str,
    current_user: Staff = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    workflow = session.get(Workflow, workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
        
    tasks = session.exec(
        select(AgentTask).where(AgentTask.workflow_id == workflow_id).order_by(AgentTask.created_at.asc())
    ).all()
    
    patient = session.get(Patient, workflow.patient_id) if workflow.patient_id else None
    
    # Get associated resources for details
    bed_alloc = session.exec(
        select(Bed)
        .join(BedAllocation, BedAllocation.bed_id == Bed.id)
        .where(BedAllocation.patient_id == workflow.patient_id, BedAllocation.status == "Active")
    ).first()
    med_res = session.exec(select(MedicineReservation).where(MedicineReservation.patient_id == workflow.patient_id)).all()
    labs = session.exec(select(LabTest).where(LabTest.patient_id == workflow.patient_id)).all()
    
    return {
        "workflow": workflow,
        "patient": patient,
        "tasks": tasks,
        "resources": {
            "bed": bed_alloc.bed_number if bed_alloc else None,
            "medicines": [{"name": m.medicine_id, "quantity": m.quantity, "status": m.status} for m in med_res],
            "labs": [{"type": l.test_type, "status": l.status} for l in labs]
        }
    }

@router.post("/register")
async def register_patient_workflow(
    request: PatientRegisterRequest,
    background_tasks: BackgroundTasks,
    current_user: Staff = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # 1. Create Patient
    patient = Patient(
        first_name=request.first_name,
        last_name=request.last_name,
        date_of_birth=request.date_of_birth,
        gender=request.gender,
        phone_number=request.phone_number,
        emergency_contact=request.emergency_contact,
        emergency_phone=request.emergency_phone,
        medical_history=request.medical_history
    )
    session.add(patient)
    session.commit()
    session.refresh(patient)
    
    # 2. Determine Workflow Type (Emergency if Chest Pain or SPO2 low or BP high)
    is_emergency = "chest pain" in request.symptoms.lower() or "heart attack" in request.symptoms.lower() or request.vitals.spo2 < 90
    workflow_type = "ChestPainEmergency" if is_emergency else "RoutineCheckin"
    workflow_id = f"WP-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    
    # 3. Create Workflow Record
    workflow = Workflow(
        id=workflow_id,
        patient_id=patient.id,
        workflow_type=workflow_type,
        status="Active",
        started_at=datetime.utcnow()
    )
    session.add(workflow)
    
    # 4. Log Intake Task
    intake_task = AgentTask(
        workflow_id=workflow_id,
        assigned_agent="IntakeAgent",
        task_description="Patient registration and intake form parsing",
        status="Completed",
        input_data=json.dumps({"symptoms": request.symptoms, "vitals": request.vitals.dict()}),
        output_data=json.dumps({"patient_id": patient.id}),
        completed_at=datetime.utcnow()
    )
    session.add(intake_task)
    
    # 5. Log Audit Trail
    audit = AuditLog(
        workflow_id=workflow_id,
        actor="IntakeAgent",
        action_type="DatabaseChange",
        description=f"Registered patient {patient.first_name} {patient.last_name} and started {workflow_type} workflow.",
        details_json=json.dumps({"patient_id": patient.id, "vitals": request.vitals.dict()})
    )
    session.add(audit)
    
    session.commit()
    
    # 6. Kick off Multi-Agent Execution in Background
    # We will import the supervisor runner here to execute async agent coordination
    from backend.agents.supervisor import start_workflow_execution
    background_tasks.add_task(start_workflow_execution, workflow_id, patient.id, request.symptoms, request.vitals.dict())
    
    return {
        "workflow_id": workflow_id,
        "patient_id": patient.id,
        "workflow_type": workflow_type,
        "status": "Active"
    }

@router.post("/{workflow_id}/approve/{task_id}")
async def approve_workflow_task(
    workflow_id: str,
    task_id: int,
    current_user: Staff = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    task = session.get(AgentTask, task_id)
    if not task or task.workflow_id != workflow_id:
        raise HTTPException(status_code=404, detail="Agent task not found")
        
    if task.status != "Awaiting Approval":
        raise HTTPException(status_code=400, detail="Task is not awaiting approval")
        
    # Approve task
    task.status = "Completed"
    task.completed_at = datetime.utcnow()
    
    # Log Audit
    audit = AuditLog(
        workflow_id=workflow_id,
        actor=f"Dr. / Admin: {current_user.first_name} {current_user.last_name}",
        action_type="ApprovalGranted",
        description=f"Granted human-in-the-loop approval for task: {task.task_description}",
        details_json=json.dumps({"approved_by": current_user.email, "role": current_user.role})
    )
    session.add(audit)
    session.add(task)
    
    # Resume workflow execution in background
    from backend.agents.supervisor import resume_workflow_execution
    session.commit()
    
    # Resume agent
    await resume_workflow_execution(workflow_id)
    
    return {"success": True}

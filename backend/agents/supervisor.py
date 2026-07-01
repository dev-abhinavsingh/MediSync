import asyncio
import json
from datetime import datetime
from sqlmodel import Session, create_engine, select
from backend.models.models import Workflow, AgentTask, AuditLog
from backend.agents.message_bus import message_bus
from backend.agents.worker_agents import (
    TriageAgent, DoctorCoordinationAgent, ICUResourceAgent, 
    BedManagementAgent, PharmacyAgent, LaboratoryAgent, NotificationAgent
)

DATABASE_URL = "sqlite:///c:/Users/Abhinav Singh/OneDrive/Desktop/medisync/medisync.db"
engine = create_engine(DATABASE_URL)

# Workflow task coordinators dictionary to wake up suspended loops
_active_tasks = {}

async def log_and_broadcast(session: Session, workflow_id: str, agent: str, action_type: str, desc: str, details: dict):
    # Create Audit Log
    log = AuditLog(
        workflow_id=workflow_id,
        actor=agent,
        action_type=action_type,
        description=desc,
        details_json=json.dumps(details)
    )
    session.add(log)
    session.commit()
    session.refresh(log)
    
    # Broadcast to WebSockets
    await message_bus.broadcast("AUDIT_LOG", {
        "id": log.id,
        "workflow_id": workflow_id,
        "actor": agent,
        "action_type": action_type,
        "description": desc,
        "timestamp": log.timestamp.isoformat()
    })

async def create_agent_task(session: Session, workflow_id: str, agent: str, desc: str, status: str = "Pending", input_data: dict = None) -> AgentTask:
    task = AgentTask(
        workflow_id=workflow_id,
        assigned_agent=agent,
        task_description=desc,
        status=status,
        input_data=json.dumps(input_data) if input_data else None,
        created_at=datetime.utcnow()
    )
    session.add(task)
    session.commit()
    session.refresh(task)
    
    # Broadcast new task status
    await message_bus.broadcast("TASK_UPDATE", {
        "id": task.id,
        "workflow_id": workflow_id,
        "assigned_agent": agent,
        "task_description": desc,
        "status": status,
        "created_at": task.created_at.isoformat()
    })
    
    return task

async def update_task_status(session: Session, task: AgentTask, status: str, output_data: dict = None):
    task.status = status
    if status == "Completed":
        task.completed_at = datetime.utcnow()
    if output_data:
        task.output_data = json.dumps(output_data)
    session.add(task)
    session.commit()
    
    # Broadcast task status update
    await message_bus.broadcast("TASK_UPDATE", {
        "id": task.id,
        "workflow_id": task.workflow_id,
        "assigned_agent": task.assigned_agent,
        "task_description": task.task_description,
        "status": status,
        "output_data": output_data,
        "completed_at": task.completed_at.isoformat() if task.completed_at else None
    })

async def run_emergency_sequence(workflow_id: str, patient_id: int, symptoms: str, vitals: dict):
    """
    State machine that runs the emergency myocardial infraction / chest pain clinical operations protocol.
    """
    print(f"[SUPERVISOR] Kicking off Emergency Operations Sequence for Workflow {workflow_id}...")
    
    with Session(engine) as session:
        workflow = session.get(Workflow, workflow_id)
        if not workflow:
            return
            
    # Instantiate agents
    triage_agent = TriageAgent()
    doctor_agent = DoctorCoordinationAgent()
    icu_agent = ICUResourceAgent()
    pharmacy_agent = PharmacyAgent()
    lab_agent = LaboratoryAgent()
    notify_agent = NotificationAgent()

    # Step 1: Triage assessment
    with Session(engine) as session:
        triage_task = await create_agent_task(session, workflow_id, "TriageAgent", "Calculating triage priority level", "In Progress", {"symptoms": symptoms, "vitals": vitals})
        try:
            triage_res = await triage_agent.evaluate_triage(symptoms, vitals)
            await update_task_status(session, triage_task, "Completed", triage_res)
            await log_and_broadcast(session, workflow_id, "TriageAgent", "ToolCall", f"Calculated triage ESI Priority: {triage_res['priority_label']}", triage_res)
        except Exception as e:
            await update_task_status(session, triage_task, "Failed", {"error": str(e)})
            return

    # Step 2: Emergency Doctor Coordination
    with Session(engine) as session:
        doc_task = await create_agent_task(session, workflow_id, "DoctorCoordinationAgent", "Finding and assigning an available emergency cardiologist", "In Progress")
        try:
            doc_res = await doctor_agent.assign_doctor("Cardiology")
            if not doc_res["success"]:
                await update_task_status(session, doc_task, "Failed", doc_res)
                await log_and_broadcast(session, workflow_id, "DoctorCoordinationAgent", "ToolCall", "Failed to assign cardiologist: no doctor available", doc_res)
                return
            await update_task_status(session, doc_task, "Completed", doc_res)
            await log_and_broadcast(session, workflow_id, "DoctorCoordinationAgent", "ToolCall", f"Assigned doctor: {doc_res['doctor_name']}", doc_res)
        except Exception as e:
            await update_task_status(session, doc_task, "Failed", {"error": str(e)})
            return

    # Step 3: Bed allocation & ICU management
    with Session(engine) as session:
        icu_task = await create_agent_task(session, workflow_id, "ICUResourceAgent", "Querying and allocating ICU Bed", "In Progress")
        try:
            icu_res = await icu_agent.allocate_icu(patient_id)
            if icu_res.get("awaiting_approval"):
                # ICU is critical (>90%), suspend workflow for Human Approval Checkpoint
                await update_task_status(session, icu_task, "Awaiting Approval", icu_res)
                await log_and_broadcast(session, workflow_id, "ICUResourceAgent", "ApprovalRequested", "ICU Capacity Critical. Suspended workflow for Administrator authorization.", icu_res)
                
                workflow = session.get(Workflow, workflow_id)
                if workflow:
                    workflow.status = "Suspended"
                    session.add(workflow)
                    session.commit()
                
                # Save task context to wake up later
                _active_tasks[workflow_id] = {
                    "next_step": "pharmacy",
                    "patient_id": patient_id,
                    "vitals": vitals,
                    "symptoms": symptoms
                }
                return
            elif not icu_res["success"]:
                await update_task_status(session, icu_task, "Failed", icu_res)
                return
            else:
                await update_task_status(session, icu_task, "Completed", icu_res)
                await log_and_broadcast(session, workflow_id, "ICUResourceAgent", "ToolCall", "Allocated ICU Bed.", icu_res)
        except Exception as e:
            await update_task_status(session, icu_task, "Failed", {"error": str(e)})
            return

    # Continue direct sequence
    await run_pharmacy_and_labs(workflow_id, patient_id)

async def run_pharmacy_and_labs(workflow_id: str, patient_id: int):
    pharmacy_agent = PharmacyAgent()
    lab_agent = LaboratoryAgent()
    notify_agent = NotificationAgent()
    
    # Step 4: Reserve emergency medicines
    with Session(engine) as session:
        rx_task = await create_agent_task(session, workflow_id, "PharmacyAgent", "Reserving emergency cardiac medications (Aspirin & Nitroglycerin)", "In Progress")
        try:
            rx_res = await pharmacy_agent.reserve_cardiac_meds(patient_id)
            if not rx_res["success"]:
                # Notify inventory manager, but proceed clinical flow
                await update_task_status(session, rx_task, "Failed", rx_res)
                await log_and_broadcast(session, workflow_id, "PharmacyAgent", "ToolCall", "Failed to reserve medications: low inventory", rx_res)
            else:
                await update_task_status(session, rx_task, "Completed", rx_res)
                await log_and_broadcast(session, workflow_id, "PharmacyAgent", "ToolCall", "Reserved cardiac meds.", rx_res)
        except Exception as e:
            await update_task_status(session, rx_task, "Failed", {"error": str(e)})

    # Step 5: Schedule emergency labs
    with Session(engine) as session:
        lab_task = await create_agent_task(session, workflow_id, "LaboratoryAgent", "Scheduling STAT ECG & Troponin blood panel", "In Progress")
        try:
            lab_res = await lab_agent.schedule_stat_labs(patient_id)
            if not lab_res["success"]:
                await update_task_status(session, lab_task, "Failed", lab_res)
            else:
                await update_task_status(session, lab_task, "Completed", lab_res)
                await log_and_broadcast(session, workflow_id, "LaboratoryAgent", "ToolCall", "Scheduled STAT ECG and Troponin blood tests.", lab_res)
        except Exception as e:
            await update_task_status(session, lab_task, "Failed", {"error": str(e)})

    # Step 6: Trigger alert notification broadcast
    with Session(engine) as session:
        notify_task = await create_agent_task(session, workflow_id, "NotificationAgent", "Broadcasting alerts to ED staff console", "In Progress")
        try:
            await notify_agent.broadcast_emergency(f"Emergency cardiac case (Patient ID {patient_id}) admitted to ICU bed. Assigned cardiologist notified.")
            await update_task_status(session, notify_task, "Completed", {"success": True})
            await log_and_broadcast(session, workflow_id, "NotificationAgent", "ToolCall", "Pushed WebSocket notifications to all consoles.", {})
        except Exception as e:
            await update_task_status(session, notify_task, "Failed", {"error": str(e)})

    # Complete Workflow
    with Session(engine) as session:
        workflow = session.get(Workflow, workflow_id)
        if workflow:
            workflow.status = "Completed"
            workflow.completed_at = datetime.utcnow()
            session.add(workflow)
            session.commit()
            
            # Broadcast workflow status update
            await message_bus.broadcast("WORKFLOW_COMPLETED", {
                "workflow_id": workflow_id,
                "status": "Completed",
                "completed_at": workflow.completed_at.isoformat()
            })
            await log_and_broadcast(session, workflow_id, "SupervisorAgent", "DatabaseChange", "Workflow completed successfully. Patient in stable custody of ICU.", {})

async def start_workflow_execution(workflow_id: str, patient_id: int, symptoms: str, vitals: dict):
    """
    Fires the background agent execution logic.
    """
    await run_emergency_sequence(workflow_id, patient_id, symptoms, vitals)

async def resume_workflow_execution(workflow_id: str):
    """
    Resumes a workflow suspended for human approval.
    """
    print(f"[SUPERVISOR] Resuming Workflow {workflow_id} post human approval...")
    
    with Session(engine) as session:
        workflow = session.get(Workflow, workflow_id)
        if not workflow:
            return
        workflow.status = "Active"
        session.add(workflow)
        session.commit()
        
    context = _active_tasks.pop(workflow_id, None)
    if context:
        patient_id = context["patient_id"]
        # Trigger pharmacy & lab steps
        asyncio.create_task(run_pharmacy_and_labs(workflow_id, patient_id))

import sys
import os
import json
import pytest
import asyncio
from datetime import datetime
from sqlmodel import Session, create_engine, select, SQLModel

# Adjust path to import schemas and agents
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database import seed_data
from backend.models.models import Patient, Bed, Room, Workflow, AgentTask, AuditLog
from backend.agents.supervisor import start_workflow_execution, resume_workflow_execution

DATABASE_URL = "sqlite:///c:/Users/Abhinav Singh/OneDrive/Desktop/medisync/medisync.db"
engine = create_engine(DATABASE_URL)

@pytest.fixture(autouse=True)
def setup_database():
    """Initializes and seeds the database before running tests."""
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    seed_data()

@pytest.mark.asyncio
async def test_chest_pain_emergency_workflow_standard():
    """Tests the standard chest pain operations workflow under normal capacity."""
    # 1. Register a test patient
    with Session(engine) as session:
        patient = Patient(
            first_name="Arthur", last_name="Dent", 
            date_of_birth=datetime.strptime("1970-05-12", "%Y-%m-%d").date(),
            gender="Male", phone_number="555-0199"
        )
        session.add(patient)
        session.commit()
        session.refresh(patient)
        patient_id = patient.id
        
        # Start a workflow record
        workflow_id = "WP-TEST-STANDARD"
        workflow = Workflow(
            id=workflow_id,
            patient_id=patient_id,
            workflow_type="ChestPainEmergency",
            status="Active"
        )
        session.add(workflow)
        session.commit()

    # 2. Run the supervisor orchestration loop in-memory
    vitals = {
        "systolic_bp": 140, "diastolic_bp": 95, "heart_rate": 105,
        "respiratory_rate": 22, "spo2": 89, "temperature": 37.2
    }
    await start_workflow_execution(workflow_id, patient_id, "severe chest pain radiating to left arm", vitals)

    # 3. Assertions: Verify database state at completion
    with Session(engine) as session:
        # Workflow should be complete
        workflow = session.get(Workflow, workflow_id)
        assert workflow.status == "Completed"

        # Check assigned tasks
        tasks = session.exec(
            select(AgentTask).where(AgentTask.workflow_id == workflow_id)
        ).all()
        
        # Verify agents completed their tasks
        task_agents = [t.assigned_agent for t in tasks]
        assert "TriageAgent" in task_agents
        assert "DoctorCoordinationAgent" in task_agents
        assert "ICUResourceAgent" in task_agents
        assert "PharmacyAgent" in task_agents
        assert "LaboratoryAgent" in task_agents
        assert "NotificationAgent" in task_agents

        for task in tasks:
            assert task.status == "Completed"

        # Verify audit logs exist
        logs = session.exec(
            select(AuditLog).where(AuditLog.workflow_id == workflow_id)
        ).all()
        assert len(logs) > 0

@pytest.mark.asyncio
async def test_icu_critical_suspension_and_approval():
    """Tests workflow suspension when ICU capacity is critical, followed by human approval."""
    # 1. Force ICU Beds to Occupied status to trigger >90% occupancy constraint
    with Session(engine) as session:
        icu_beds = session.exec(select(Bed).join(Room).where(Room.room_type == "ICU")).all()
        for bed in icu_beds:
            bed.status = "Occupied"
            session.add(bed)
        session.commit()

        # Create patient
        patient = Patient(
            first_name="Ford", last_name="Prefect", 
            date_of_birth=datetime.strptime("1968-09-22", "%Y-%m-%d").date(),
            gender="Male"
        )
        session.add(patient)
        session.commit()
        session.refresh(patient)
        patient_id = patient.id
        
        # Create workflow
        workflow_id = "WP-TEST-SUSPEND"
        workflow = Workflow(
            id=workflow_id,
            patient_id=patient_id,
            workflow_type="ChestPainEmergency",
            status="Active"
        )
        session.add(workflow)
        session.commit()

    # 2. Run supervisor loop
    vitals = {
        "systolic_bp": 138, "diastolic_bp": 90, "heart_rate": 98,
        "respiratory_rate": 20, "spo2": 88, "temperature": 37.0
    }
    await start_workflow_execution(workflow_id, patient_id, "severe chest tightness and breathlessness", vitals)

    # 3. Assertions: Workflow should be Suspended, ICU task Awaiting Approval
    with Session(engine) as session:
        workflow = session.get(Workflow, workflow_id)
        assert workflow.status == "Suspended"

        icu_task = session.exec(
            select(AgentTask).where(
                AgentTask.workflow_id == workflow_id,
                AgentTask.assigned_agent == "ICUResourceAgent"
            )
        ).first()
        assert icu_task.status == "Awaiting Approval"

        # Tasks after ICU allocation (Pharmacy, Lab, Notification) should NOT have started yet
        all_tasks = session.exec(
            select(AgentTask).where(AgentTask.workflow_id == workflow_id)
        ).all()
        task_agents = [t.assigned_agent for t in all_tasks]
        assert "PharmacyAgent" not in task_agents
        assert "LaboratoryAgent" not in task_agents

    # 4. Simulate human granting approval via dashboard
    # This edits the task status to Completed and calls resume
    with Session(engine) as session:
        icu_task = session.exec(
            select(AgentTask).where(
                AgentTask.workflow_id == workflow_id,
                AgentTask.assigned_agent == "ICUResourceAgent"
            )
        ).first()
        icu_task.status = "Completed"
        session.add(icu_task)
        
        # Record approval log
        approval_log = AuditLog(
            workflow_id=workflow_id,
            actor="Dr. Sarah Jenkins",
            action_type="ApprovalGranted",
            description="Manually authorized ICU bed reservation despite critical capacity alert."
        )
        session.add(approval_log)
        session.commit()

    # 5. Resume execution
    await resume_workflow_execution(workflow_id)
    # Wait briefly for async tasks to execute
    await asyncio.sleep(0.5)

    # 6. Verify workflow completed successfully after resuming
    with Session(engine) as session:
        workflow = session.get(Workflow, workflow_id)
        assert workflow.status == "Completed"

        # Pharmacy and lab tasks should now be complete
        final_tasks = session.exec(
            select(AgentTask).where(AgentTask.workflow_id == workflow_id)
        ).all()
        final_agents = [t.assigned_agent for t in final_tasks]
        assert "PharmacyAgent" in final_agents
        assert "LaboratoryAgent" in final_agents
        assert "NotificationAgent" in final_agents
        for t in final_tasks:
            assert t.status == "Completed"

if __name__ == "__main__":
    import asyncio
    asyncio.run(test_chest_pain_emergency_workflow_standard())
    asyncio.run(test_icu_critical_suspension_and_approval())

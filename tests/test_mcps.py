import sys
import os
import json
import pytest
from datetime import datetime
from sqlmodel import Session, create_engine, select, SQLModel

# Adjust path to import schemas and MCP servers
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database import seed_data
from backend.models.models import Patient, Bed, Room
from backend.agents.worker_agents import call_mcp_tool

DATABASE_URL = "sqlite:///c:/Users/Abhinav Singh/OneDrive/Desktop/medisync/medisync.db"
engine = create_engine(DATABASE_URL)

@pytest.fixture(autouse=True)
def setup_database():
    """Initializes and seeds the database before running tests."""
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    seed_data()

@pytest.mark.asyncio
async def test_kb_sop_search():
    """Asserts that search_sop returns the correct guidelines."""
    res = await call_mcp_tool("kb", "search_sop", {"query": "chest pain"})
    assert "SOP-ED-001" in res
    assert "Aspirin" in res

@pytest.mark.asyncio
async def test_analytics_triage_priority():
    """Asserts that ESI Triage level calculations function correctly."""
    vitals = {
        "systolic_bp": 140,
        "diastolic_bp": 90,
        "heart_rate": 95,
        "respiratory_rate": 20,
        "spo2": 89, # low oxygen
        "temperature": 37.0
    }
    res_str = await call_mcp_tool("analytics", "calculate_queue_priority", {
        "vitals_json": json.dumps(vitals),
        "symptoms": "severe pressure in chest, radiating to left arm"
    })
    result = json.loads(res_str)
    assert result["esi_level"] == 1
    assert result["requires_immediate_icu"] is True

    vitals_stable = {
        "systolic_bp": 120,
        "diastolic_bp": 80,
        "heart_rate": 72,
        "respiratory_rate": 16,
        "spo2": 99,
        "temperature": 36.8
    }
    res_stable_str = await call_mcp_tool("analytics", "calculate_queue_priority", {
        "vitals_json": json.dumps(vitals_stable),
        "symptoms": "small laceration on finger, bleeding stopped"
    })
    result_stable = json.loads(res_stable_str)
    assert result_stable["esi_level"] == 4

@pytest.mark.asyncio
async def test_doctor_availability():
    """Asserts that availability check retrieves seeded doctors."""
    res = await call_mcp_tool("db", "check_doctor_availability", {"specialization": "Cardiology"})
    assert "Dr. Sarah Jenkins" in res
    
    res_err = await call_mcp_tool("db", "check_doctor_availability", {"specialization": "Pediatrics"})
    assert "No available doctors found" in res_err

@pytest.mark.asyncio
async def test_bed_allocation_and_release():
    """Asserts that Bed allocation and releases write to SQLite correctly."""
    with Session(engine) as session:
        # Create a mock patient
        patient = Patient(
            first_name="Test", last_name="Patient", 
            date_of_birth=datetime.strptime("1990-01-01", "%Y-%m-%d").date(),
            gender="Male", medical_history="None"
        )
        session.add(patient)
        session.commit()
        session.refresh(patient)
        
        # Allocate private bed
        alloc_res = await call_mcp_tool("db", "allocate_bed", {
            "patient_id": patient.id,
            "room_type": "Private"
        })
        assert "Successfully allocated" in alloc_res
        
        # Verify status changed to Occupied in DB
        bed = session.exec(select(Bed).where(Bed.bed_number == "PR-01")).first()
        assert bed.status == "Occupied"
        
        # Release the bed
        release_res = await call_mcp_tool("db", "release_bed", {"bed_id": bed.id})
        assert "Successfully released" in release_res
        
        # Verify status reverted to Vacant
        session.refresh(bed)
        assert bed.status == "Vacant"

@pytest.mark.asyncio
async def test_reporting_daily():
    """Asserts that operational analytics reporting outputs successfully."""
    report_res = await call_mcp_tool("report", "generate_daily_report", {"date_iso": "2026-07-01"})
    assert "# Medisync Operations Report" in report_res
    assert "Resource Utilization Summary" in report_res

if __name__ == "__main__":
    pytest.main(["-v", __file__])

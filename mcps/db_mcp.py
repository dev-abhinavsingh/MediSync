import sys
import os
from datetime import datetime, date
from typing import List, Optional
from mcp.server.fastmcp import FastMCP
from sqlmodel import Session, create_engine, select

# Adjust path to import models
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.models.models import (
    Patient, Doctor, Staff, Bed, Room, Appointment, BedAllocation, Medicine, Inventory
)

DATABASE_URL = "sqlite:///c:/Users/Abhinav Singh/OneDrive/Desktop/medisync/medisync.db"
engine = create_engine(DATABASE_URL)

mcp = FastMCP("HospitalDatabase")

@mcp.resource("db://patients/{patient_id}")
def get_patient_profile(patient_id: int) -> str:
    """Fetch patient profile, history and vitals."""
    with Session(engine) as session:
        patient = session.get(Patient, patient_id)
        if not patient:
            return f"Patient with ID {patient_id} not found."
        return patient.json()

@mcp.resource("db://resources/beds")
def get_beds_availability() -> str:
    """Check occupancy details of all hospital beds."""
    with Session(engine) as session:
        beds = session.exec(select(Bed)).all()
        rooms = session.exec(select(Room)).all()
        
        details = []
        for bed in beds:
            room = next((r for r in rooms if r.id == bed.room_id), None)
            details.append({
                "bed_id": bed.id,
                "bed_number": bed.bed_number,
                "room_type": room.room_type if room else "Unknown",
                "status": bed.status
            })
        import json
        return json.dumps(details)

@mcp.tool()
def check_doctor_availability(specialization: str) -> str:
    """Find available doctors for a given specialization (e.g. Cardiology, Emergency Medicine)."""
    with Session(engine) as session:
        query = select(Doctor, Staff).join(Staff, Doctor.staff_id == Staff.id).where(
            Doctor.specialization == specialization,
            Doctor.status == "Available"
        )
        results = session.exec(query).all()
        if not results:
            return f"No available doctors found for specialization '{specialization}'."
            
        doctors_list = []
        for doc, staff in results:
            doctors_list.append({
                "doctor_id": doc.id,
                "name": f"Dr. {staff.first_name} {staff.last_name}",
                "specialization": doc.specialization,
                "status": doc.status
            })
        import json
        return json.dumps(doctors_list)

@mcp.tool()
def allocate_bed(patient_id: int, room_type: str) -> str:
    """Allocate a vacant bed of specific room type (ICU, Private, General Ward) to a patient."""
    with Session(engine) as session:
        # Check if patient exists
        patient = session.get(Patient, patient_id)
        if not patient:
            return f"Error: Patient {patient_id} not found."
            
        # Find a vacant bed
        bed_query = select(Bed).join(Room).where(
            Room.room_type == room_type,
            Bed.status == "Vacant"
        ).limit(1)
        bed = session.exec(bed_query).first()
        if not bed:
            return f"Error: No vacant bed of type '{room_type}' available."
            
        # Allocate bed
        bed.status = "Occupied"
        allocation = BedAllocation(
            bed_id=bed.id,
            patient_id=patient_id,
            allocated_at=datetime.utcnow(),
            status="Active"
        )
        
        # Update Room Occupancy
        room = session.get(Room, bed.room_id)
        if room:
            room.current_occupancy = min(room.capacity, room.current_occupancy + 1)
            
        session.add(bed)
        session.add(allocation)
        session.add(room)
        session.commit()
        
        return f"Successfully allocated bed '{bed.bed_number}' in room '{room.room_number}' to Patient ID {patient_id}."

@mcp.tool()
def release_bed(bed_id: int) -> str:
    """Release an occupied bed and mark it vacant."""
    with Session(engine) as session:
        bed = session.get(Bed, bed_id)
        if not bed:
            return f"Error: Bed ID {bed_id} not found."
            
        if bed.status == "Vacant":
            return f"Bed {bed.bed_number} is already vacant."
            
        # Mark active allocations as discharged
        alloc_query = select(BedAllocation).where(
            BedAllocation.bed_id == bed_id,
            BedAllocation.status == "Active"
        )
        allocations = session.exec(alloc_query).all()
        for alloc in allocations:
            alloc.status = "Discharged"
            alloc.released_at = datetime.utcnow()
            session.add(alloc)
            
        bed.status = "Vacant"
        room = session.get(Room, bed.room_id)
        if room:
            room.current_occupancy = max(0, room.current_occupancy - 1)
            
        session.add(bed)
        session.add(room)
        session.commit()
        return f"Successfully released Bed {bed.bed_number} and marked it vacant."

@mcp.tool()
def create_appointment(patient_id: int, doctor_id: int, scheduled_start: str) -> str:
    """Create a new doctor appointment. scheduled_start should be an ISO string."""
    try:
        start_dt = datetime.fromisoformat(scheduled_start)
    except ValueError:
        return f"Error: Invalid date format for '{scheduled_start}'. Use ISO format (YYYY-MM-DDTHH:MM:SS)."
        
    with Session(engine) as session:
        patient = session.get(Patient, patient_id)
        if not patient:
            return f"Error: Patient {patient_id} not found."
            
        doctor = session.get(Doctor, doctor_id)
        if not doctor:
            return f"Error: Doctor {doctor_id} not found."
            
        appointment = Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            scheduled_start=start_dt,
            scheduled_end=start_dt, # simplify to same end time for simulation
            status="Scheduled"
        )
        session.add(appointment)
        session.commit()
        return f"Successfully created appointment (ID: {appointment.id}) for Patient {patient_id} with Doctor {doctor_id} on {scheduled_start}."

@mcp.tool()
def update_patient_status(patient_id: int, medical_history_update: str) -> str:
    """Append notes or history description to a patient's records."""
    with Session(engine) as session:
        patient = session.get(Patient, patient_id)
        if not patient:
            return f"Error: Patient {patient_id} not found."
            
        if patient.medical_history:
            patient.medical_history += f" | Update ({datetime.utcnow().date()}): {medical_history_update}"
        else:
            patient.medical_history = medical_history_update
            
        session.add(patient)
        session.commit()
        return f"Successfully updated Patient ID {patient_id}'s medical history."

if __name__ == "__main__":
    mcp.run(transport="stdio")

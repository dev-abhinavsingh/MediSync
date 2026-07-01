import sys
import os
import json
from mcp.server.fastmcp import FastMCP
from sqlmodel import Session, create_engine, select

# Adjust path to import models
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.models.models import Bed, Doctor, Room

DATABASE_URL = "sqlite:///c:/Users/Abhinav Singh/OneDrive/Desktop/medisync/medisync.db"
engine = create_engine(DATABASE_URL)

mcp = FastMCP("AnalyticsSystem")

@mcp.tool()
def calculate_queue_priority(vitals_json: str, symptoms: str) -> str:
    """
    Calculate ESI Triage Priority Level based on vitals and symptoms.
    vitals_json keys: systolic_bp, diastolic_bp, heart_rate, respiratory_rate, spo2, temperature
    Returns ESI Priority Level 1 (Resuscitation), 2 (Emergent), 3 (Urgent), 4 (Less Urgent), 5 (Non-Urgent).
    """
    try:
        vitals = json.loads(vitals_json)
    except Exception:
        return json.dumps({"error": "Invalid vitals_json format. Must be JSON string."})

    spo2 = vitals.get("spo2", 98)
    heart_rate = vitals.get("heart_rate", 80)
    systolic = vitals.get("systolic_bp", 120)
    
    symptoms_lower = symptoms.lower()
    
    # ESI Level 1: Immediate life-saving intervention needed
    if "cardiac arrest" in symptoms_lower or "unresponsive" in symptoms_lower or spo2 < 85:
        level = 1
        reason = "Immediate resuscitation required: severe respiratory failure or cardiac threat."
    # ESI Level 2: High risk situation, confused/lethargic/disoriented, or severe pain
    elif "chest pain" in symptoms_lower or "heart attack" in symptoms_lower or spo2 < 90 or heart_rate > 130 or heart_rate < 40 or systolic > 200:
        level = 1  # Chest pain emergency is treated as Level 1 for immediate cardiology dispatch
        reason = "High risk emergency chest pain / potential myocardial infarction."
    elif "stroke" in symptoms_lower or "difficulty breathing" in symptoms_lower or "dyspnea" in symptoms_lower or spo2 < 92:
        level = 2
        reason = "Emergent threat to organs or severe respiratory distress."
    # ESI Level 3: Multiple resources required, but vitals stable
    elif "abdominal pain" in symptoms_lower or "fracture" in symptoms_lower or vitals.get("temperature", 37.0) > 39.0:
        level = 3
        reason = "Urgent: requires diagnostics (labs/imaging) and medications, stable vitals."
    # ESI Level 4: Simple resource required
    elif "sore throat" in symptoms_lower or "minor cut" in symptoms_lower or "sprain" in symptoms_lower or "cut" in symptoms_lower or "laceration" in symptoms_lower:
        level = 4
        reason = "Less urgent: single resource required (e.g. prescription, simple suture)."
    # ESI Level 5: Non-urgent
    else:
        level = 5
        reason = "Non-urgent: primary care issue, no resources needed."
        
    return json.dumps({
        "esi_level": level,
        "priority_label": f"ESI Level {level}",
        "reason": reason,
        "requires_immediate_icu": level == 1 and ("chest pain" in symptoms_lower or spo2 < 90)
    })

@mcp.tool()
def get_utilization_stats() -> str:
    """Get calculated metrics on bed occupancy and doctor availability."""
    with Session(engine) as session:
        beds = session.exec(select(Bed)).all()
        rooms = session.exec(select(Room)).all()
        doctors = session.exec(select(Doctor)).all()
        
        total_beds = len(beds)
        occupied_beds = len([b for b in beds if b.status == "Occupied"])
        
        icu_beds = [b for b in beds if next((r.room_type for r in rooms if r.id == b.room_id), "") == "ICU"]
        icu_total = len(icu_beds)
        icu_occupied = len([b for b in icu_beds if b.status == "Occupied"])
        
        total_docs = len(doctors)
        available_docs = len([d for d in doctors if d.status == "Available"])
        
        return json.dumps({
            "bed_occupancy_percent": round((occupied_beds / total_beds) * 100, 1) if total_beds > 0 else 0,
            "icu_occupancy_percent": round((icu_occupied / icu_total) * 100, 1) if icu_total > 0 else 0,
            "doctor_availability_percent": round((available_docs / total_docs) * 100, 1) if total_docs > 0 else 0,
            "icu_critical_alert": icu_occupied / icu_total >= 0.9 if icu_total > 0 else False
        })

if __name__ == "__main__":
    mcp.run(transport="stdio")

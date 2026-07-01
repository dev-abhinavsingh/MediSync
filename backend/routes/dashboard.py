from fastapi import APIRouter, Depends
from sqlmodel import Session, select, func
from backend.database import get_session
from backend.models.models import (
    Bed, Doctor, Room, Inventory, Medicine, Notification, AuditLog, Patient, Appointment
)
from backend.routes.auth import get_current_user
from backend.models.models import Staff

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])

@router.get("/stats")
def get_dashboard_stats(
    current_user: Staff = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # Beds occupancy
    total_beds = len(session.exec(select(Bed)).all())
    occupied_beds = len(session.exec(select(Bed).where(Bed.status == "Occupied")).all())
    icu_total = len(session.exec(select(Bed).join(Room).where(Room.room_type == "ICU")).all())
    icu_occupied = len(session.exec(select(Bed).join(Room).where(Room.room_type == "ICU", Bed.status == "Occupied")).all())
    
    # Doctor load
    total_doctors = len(session.exec(select(Doctor)).all())
    available_doctors = len(session.exec(select(Doctor).where(Doctor.status == "Available")).all())
    
    # Inventory safety alerts
    low_inventory = session.exec(
        select(Inventory).where(Inventory.quantity_available <= Inventory.safety_stock_threshold)
    ).all()
    
    # Wait Times / Patient counts
    active_patients = len(session.exec(select(Patient)).all())
    pending_appointments = len(session.exec(select(Appointment).where(Appointment.status == "Scheduled")).all())
    
    return {
        "beds": {
            "total": total_beds,
            "occupied": occupied_beds,
            "available": total_beds - occupied_beds,
            "occupancy_rate": round((occupied_beds / total_beds) * 100, 1) if total_beds > 0 else 0
        },
        "icu": {
            "total": icu_total,
            "occupied": icu_occupied,
            "available": icu_total - icu_occupied,
            "occupancy_rate": round((icu_occupied / icu_total) * 100, 1) if icu_total > 0 else 0
        },
        "doctors": {
            "total": total_doctors,
            "available": available_doctors,
            "busy": total_doctors - available_doctors
        },
        "inventory_warnings_count": len(low_inventory),
        "active_patients": active_patients,
        "pending_appointments": pending_appointments
    }

@router.get("/resources")
def get_resource_details(
    current_user: Staff = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    beds = session.exec(select(Bed)).all()
    rooms = session.exec(select(Room)).all()
    
    doctors_query = select(Doctor, Staff).join(Staff, Doctor.staff_id == Staff.id)
    doctors_data = session.exec(doctors_query).all()
    
    formatted_doctors = []
    for doc, staff in doctors_data:
        formatted_doctors.append({
            "id": doc.id,
            "name": f"Dr. {staff.first_name} {staff.last_name}",
            "specialization": doc.specialization,
            "status": doc.status,
            "email": staff.email
        })
        
    formatted_beds = []
    for bed in beds:
        room = next((r for r in rooms if r.id == bed.room_id), None)
        formatted_beds.append({
            "id": bed.id,
            "bed_number": bed.bed_number,
            "room_number": room.room_number if room else "N/A",
            "room_type": room.room_type if room else "N/A",
            "status": bed.status
        })

    return {
        "doctors": formatted_doctors,
        "beds": formatted_beds
    }

@router.get("/inventory")
def get_inventory_details(
    current_user: Staff = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    query = select(Inventory, Medicine).join(Medicine, Inventory.medicine_id == Medicine.id)
    results = session.exec(query).all()
    
    items = []
    for inv, med in results:
        items.append({
            "id": inv.id,
            "medicine_id": med.id,
            "name": med.name,
            "generic_name": med.generic_name,
            "category": med.category,
            "quantity_available": inv.quantity_available,
            "safety_stock_threshold": inv.safety_stock_threshold,
            "location_bin": inv.location_bin,
            "needs_restock": inv.quantity_available <= inv.safety_stock_threshold
        })
    return items

@router.get("/notifications")
def get_notifications(
    current_user: Staff = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # Return all notifications matching user role or 'All'
    query = select(Notification).where(
        (Notification.recipient_role == current_user.role) | (Notification.recipient_role == "All")
    ).order_by(Notification.created_at.desc())
    return session.exec(query).all()

@router.post("/notifications/mark-read/{notif_id}")
def mark_notification_read(
    notif_id: int,
    current_user: Staff = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    notif = session.get(Notification, notif_id)
    if notif:
        notif.is_read = True
        session.add(notif)
        session.commit()
        return {"success": True}
    return {"success": False, "error": "Notification not found"}

@router.get("/audit-logs")
def get_audit_logs(
    current_user: Staff = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # Only Admin, Doctor and EmergencyControl roles can view audit logs
    if current_user.role not in ["Admin", "Doctor", "EmergencyControl"]:
         return []
    query = select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(100)
    return session.exec(query).all()

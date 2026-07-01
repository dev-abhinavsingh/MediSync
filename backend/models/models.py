from datetime import date, datetime
from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship

class Department(SQLModel, table=True):
    __tablename__ = "departments"
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    code: str = Field(unique=True)
    description: Optional[str] = None

class Patient(SQLModel, table=True):
    __tablename__ = "patients"
    id: Optional[int] = Field(default=None, primary_key=True)
    first_name: str
    last_name: str
    date_of_birth: date
    gender: str
    phone_number: Optional[str] = None
    emergency_contact: Optional[str] = None
    emergency_phone: Optional[str] = None
    medical_history: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

class Staff(SQLModel, table=True):
    __tablename__ = "staff"
    id: Optional[int] = Field(default=None, primary_key=True)
    first_name: str
    last_name: str
    role: str  # 'Doctor', 'Nurse', 'Receptionist', 'Admin', 'InventoryManager'
    department_id: Optional[int] = Field(default=None, foreign_key="departments.id")
    email: str = Field(unique=True, index=True)
    password_hash: str
    is_active: bool = Field(default=True)

class Doctor(SQLModel, table=True):
    __tablename__ = "doctors"
    id: Optional[int] = Field(default=None, primary_key=True)
    staff_id: int = Field(foreign_key="staff.id", unique=True)
    specialization: str
    license_number: str = Field(unique=True)
    status: str = Field(default="Available")  # 'Available', 'In Surgery', 'Off Duty', 'On Break'

class Room(SQLModel, table=True):
    __tablename__ = "rooms"
    id: Optional[int] = Field(default=None, primary_key=True)
    room_number: str = Field(unique=True)
    room_type: str  # 'General Ward', 'ICU', 'Semi-Private', 'Private'
    department_id: int = Field(foreign_key="departments.id")
    capacity: int
    current_occupancy: int = Field(default=0)

class Bed(SQLModel, table=True):
    __tablename__ = "beds"
    id: Optional[int] = Field(default=None, primary_key=True)
    room_id: int = Field(foreign_key="rooms.id")
    bed_number: str
    status: str = Field(default="Vacant")  # 'Vacant', 'Occupied', 'Cleaning', 'Maintenance'

class BedAllocation(SQLModel, table=True):
    __tablename__ = "bed_allocations"
    id: Optional[int] = Field(default=None, primary_key=True)
    bed_id: int = Field(foreign_key="beds.id")
    patient_id: int = Field(foreign_key="patients.id")
    allocated_at: datetime = Field(default_factory=datetime.utcnow)
    released_at: Optional[datetime] = None
    status: str = Field(default="Active")  # 'Active', 'Discharged'

class Appointment(SQLModel, table=True):
    __tablename__ = "appointments"
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: int = Field(foreign_key="patients.id")
    doctor_id: int = Field(foreign_key="doctors.id")
    scheduled_start: datetime
    scheduled_end: datetime
    status: str = Field(default="Scheduled")  # 'Scheduled', 'Completed', 'Cancelled', 'No Show'
    notes: Optional[str] = None

class Medicine(SQLModel, table=True):
    __tablename__ = "medicines"
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True)
    generic_name: str
    category: Optional[str] = None
    description: Optional[str] = None

class Inventory(SQLModel, table=True):
    __tablename__ = "inventory"
    id: Optional[int] = Field(default=None, primary_key=True)
    medicine_id: int = Field(foreign_key="medicines.id", unique=True)
    quantity_available: int = Field(default=0)
    safety_stock_threshold: int = Field(default=10)
    location_bin: Optional[str] = None

class MedicineReservation(SQLModel, table=True):
    __tablename__ = "medicine_reservations"
    id: Optional[int] = Field(default=None, primary_key=True)
    medicine_id: int = Field(foreign_key="medicines.id")
    patient_id: int = Field(foreign_key="patients.id")
    quantity: int
    reserved_at: datetime = Field(default_factory=datetime.utcnow)
    status: str = Field(default="Reserved")  # 'Reserved', 'Dispensed', 'Cancelled'

class Laboratory(SQLModel, table=True):
    __tablename__ = "laboratories"
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True)
    location: Optional[str] = None

class LabTest(SQLModel, table=True):
    __tablename__ = "lab_tests"
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: int = Field(foreign_key="patients.id")
    lab_id: int = Field(foreign_key="laboratories.id")
    test_type: str  # 'ECG', 'Troponin Vitals', 'Blood Panel'
    priority: str = Field(default="Routine")  # 'Routine', 'Stat'
    status: str = Field(default="Pending")  # 'Pending', 'Sample Collected', 'Processing', 'Completed'
    result_summary: Optional[str] = None
    scheduled_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None

class Ambulance(SQLModel, table=True):
    __tablename__ = "ambulances"
    id: Optional[int] = Field(default=None, primary_key=True)
    vehicle_number: str = Field(unique=True)
    status: str = Field(default="Available")  # 'Available', 'Dispatched', 'Maintenance'
    driver_name: str
    current_location: Optional[str] = None
    eta_minutes: Optional[int] = None

class AmbulanceDispatch(SQLModel, table=True):
    __tablename__ = "ambulance_dispatches"
    id: Optional[int] = Field(default=None, primary_key=True)
    ambulance_id: int = Field(foreign_key="ambulances.id")
    patient_id: Optional[int] = Field(default=None, foreign_key="patients.id")
    dispatch_reason: str
    dispatched_at: datetime = Field(default_factory=datetime.utcnow)
    returned_at: Optional[datetime] = None
    status: str = Field(default="Dispatched")  # 'Dispatched', 'Completed', 'Cancelled'

class Workflow(SQLModel, table=True):
    __tablename__ = "workflows"
    id: str = Field(primary_key=True)  # UUID or formatted string e.g. WP-2026-CHESTPAIN
    patient_id: Optional[int] = Field(default=None, foreign_key="patients.id")
    workflow_type: str  # 'ChestPainEmergency', 'RoutineCheckin', 'ElectiveSurgery'
    status: str = Field(default="Active")  # 'Active', 'Completed', 'Failed', 'Suspended'
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None

class AgentTask(SQLModel, table=True):
    __tablename__ = "agent_tasks"
    id: Optional[int] = Field(default=None, primary_key=True)
    workflow_id: str = Field(foreign_key="workflows.id")
    assigned_agent: str  # e.g., 'TriageAgent'
    task_description: str
    status: str = Field(default="Pending")  # 'Pending', 'In Progress', 'Completed', 'Failed', 'Awaiting Approval'
    input_data: Optional[str] = None  # JSON string
    output_data: Optional[str] = None  # JSON string
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None

class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_logs"
    id: Optional[int] = Field(default=None, primary_key=True)
    workflow_id: Optional[str] = Field(default=None, foreign_key="workflows.id")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    actor: str  # e.g., 'SupervisorAgent', 'SystemAdmin', 'Dr. Jenkins'
    action_type: str  # 'ToolCall', 'DatabaseChange', 'ApprovalGranted'
    description: str
    details_json: Optional[str] = None  # JSON string

class Notification(SQLModel, table=True):
    __tablename__ = "notifications"
    id: Optional[int] = Field(default=None, primary_key=True)
    recipient_role: str  # 'Receptionist', 'Doctor', 'Nurse', 'Admin', 'InventoryManager'
    title: str
    body: str
    priority: str = Field(default="Info")  # 'Info', 'Warning', 'Emergency'
    is_read: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)

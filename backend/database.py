import os
from datetime import date, datetime
from sqlmodel import SQLModel, create_engine, Session, select
from passlib.context import CryptContext
from backend.models.models import (
    Department, Staff, Doctor, Room, Bed, Medicine, Inventory, Laboratory, Ambulance
)

# Password hashing configuration
pwd_context = CryptContext(schemes=["sha256_crypt"], deprecated="auto")

DATABASE_URL = "sqlite:///c:/Users/Abhinav Singh/OneDrive/Desktop/medisync/medisync.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

def get_session():
    with Session(engine) as session:
        yield session

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def init_db():
    SQLModel.metadata.create_all(engine)
    seed_data()

def seed_data():
    with Session(engine) as session:
        # Check if already seeded
        if session.exec(select(Department)).first() is not None:
            return  # Database already seeded

        print("Seeding database with operational metadata and roles...")

        # 1. Seed Departments
        dept_er = Department(name="Emergency Department", code="ER", description="Immediate critical care")
        dept_cardio = Department(name="Cardiology", code="CARD", description="Heart and circulatory system care")
        dept_icu = Department(name="Intensive Care Unit", code="ICU", description="24/7 high intensity life support")
        dept_ward = Department(name="General Ward", code="WARD", description="Standard recovery ward")
        
        session.add_all([dept_er, dept_cardio, dept_icu, dept_ward])
        session.commit()
        session.refresh(dept_er)
        session.refresh(dept_cardio)
        session.refresh(dept_icu)
        session.refresh(dept_ward)

        # 2. Seed Staff (Logins)
        password_hash = hash_password("password123")
        
        staff_admin = Staff(
            first_name="Alice", last_name="Admin", role="Admin",
            email="admin@medisync.local", password_hash=password_hash
        )
        staff_reception = Staff(
            first_name="Bob", last_name="Reception", role="Receptionist",
            email="reception@medisync.local", password_hash=password_hash
        )
        staff_inventory = Staff(
            first_name="Ian", last_name="Inventory", role="InventoryManager",
            email="inventory@medisync.local", password_hash=password_hash
        )
        staff_jenkins = Staff(
            first_name="Sarah", last_name="Jenkins", role="Doctor",
            department_id=dept_cardio.id, email="dr.jenkins@medisync.local", password_hash=password_hash
        )
        staff_chen = Staff(
            first_name="Robert", last_name="Chen", role="Doctor",
            department_id=dept_er.id, email="dr.chen@medisync.local", password_hash=password_hash
        )

        session.add_all([staff_admin, staff_reception, staff_inventory, staff_jenkins, staff_chen])
        session.commit()
        session.refresh(staff_jenkins)
        session.refresh(staff_chen)

        # 3. Seed Doctors Metadata
        doc_jenkins = Doctor(
            staff_id=staff_jenkins.id, specialization="Cardiology",
            license_number="LIC-12345", status="Available"
        )
        doc_chen = Doctor(
            staff_id=staff_chen.id, specialization="Emergency Medicine",
            license_number="LIC-67890", status="Available"
        )
        session.add_all([doc_jenkins, doc_chen])

        # 4. Seed Rooms and Beds
        # ICU Room 101 (Capacity 2)
        room_icu = Room(room_number="ICU-101", room_type="ICU", department_id=dept_icu.id, capacity=2, current_occupancy=0)
        # General Ward Room 301 (Capacity 4)
        room_ward = Room(room_number="GW-301", room_type="General Ward", department_id=dept_ward.id, capacity=4, current_occupancy=0)
        # Private Room 201 (Capacity 1)
        room_private = Room(room_number="PR-201", room_type="Private", department_id=dept_ward.id, capacity=1, current_occupancy=0)

        session.add_all([room_icu, room_ward, room_private])
        session.commit()
        session.refresh(room_icu)
        session.refresh(room_ward)
        session.refresh(room_private)

        # Beds for ICU
        bed_icu1 = Bed(room_id=room_icu.id, bed_number="ICU-01", status="Vacant")
        bed_icu2 = Bed(room_id=room_icu.id, bed_number="ICU-02", status="Vacant")
        
        # Beds for General Ward
        bed_gw1 = Bed(room_id=room_ward.id, bed_number="GW-01", status="Vacant")
        bed_gw2 = Bed(room_id=room_ward.id, bed_number="GW-02", status="Vacant")
        bed_gw3 = Bed(room_id=room_ward.id, bed_number="GW-03", status="Vacant")
        bed_gw4 = Bed(room_id=room_ward.id, bed_number="GW-04", status="Vacant")

        # Bed for Private
        bed_pr1 = Bed(room_id=room_private.id, bed_number="PR-01", status="Vacant")

        session.add_all([bed_icu1, bed_icu2, bed_gw1, bed_gw2, bed_gw3, bed_gw4, bed_pr1])

        # 5. Seed Medicines and Inventory
        meds = [
            ("Aspirin", "Aspirin", "Cardiac", "Blood thinner used during chest pain incidents", 100, 10, "A-12"),
            ("Nitroglycerin", "Nitroglycerin", "Cardiac", "Vasodilator for cardiac chest pain", 50, 5, "N-04"),
            ("Heparin", "Heparin", "Cardiac", "Anticoagulant", 30, 5, "H-02"),
            ("Morphine", "Morphine", "Analgesic", "Narcotic pain reliever", 20, 5, "M-01"),
            ("Metoprolol", "Metoprolol", "Cardiac", "Beta-blocker for heart rate control", 80, 10, "M-08")
        ]

        for name, generic, cat, desc, qty, threshold, bin_loc in meds:
            medicine = Medicine(name=name, generic_name=generic, category=cat, description=desc)
            session.add(medicine)
            session.commit()
            session.refresh(medicine)
            
            inv = Inventory(medicine_id=medicine.id, quantity_available=qty, safety_stock_threshold=threshold, location_bin=bin_loc)
            session.add(inv)

        # 6. Seed Laboratories
        lab_central = Laboratory(name="Central Diagnostic Laboratory", location="Floor 1, Wing A")
        lab_radiology = Laboratory(name="Radiology & Imaging Center", location="Floor 1, Wing B")
        session.add_all([lab_central, lab_radiology])

        # 7. Seed Ambulances
        amb1 = Ambulance(vehicle_number="AMB-01", status="Available", driver_name="John Doe", current_location="Hospital ER Bay", eta_minutes=0)
        amb2 = Ambulance(vehicle_number="AMB-02", status="Available", driver_name="Jane Smith", current_location="Sector 5 Station", eta_minutes=15)
        session.add_all([amb1, amb2])

        session.commit()
        print("Database seed complete.")

if __name__ == "__main__":
    init_db()

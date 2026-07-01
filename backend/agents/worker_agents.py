import sys
import os
import json
from typing import List, Dict, Any, Optional
from sqlmodel import Session, select

# Adjust path to import MCPS and Database
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from backend.database import engine
from mcps.db_mcp import mcp as db_mcp
from mcps.notify_mcp import mcp as notify_mcp
from mcps.report_mcp import mcp as report_mcp
from mcps.kb_mcp import mcp as kb_mcp
from mcps.analytics_mcp import mcp as analytics_mcp

MCP_SERVERS = {
    "db": db_mcp,
    "notify": notify_mcp,
    "report": report_mcp,
    "kb": kb_mcp,
    "analytics": analytics_mcp
}

async def call_mcp_tool(server_name: str, tool_name: str, arguments: dict) -> Any:
    """Helper to dispatch tool execution to the respective FastMCP server instance using async call_tool."""
    server = MCP_SERVERS.get(server_name)
    if not server:
        raise ValueError(f"MCP Server '{server_name}' not found.")
        
    result = await server.call_tool(tool_name, arguments)
    
    # FastMCP call_tool returns a tuple (contents_list, metadata_dict)
    if isinstance(result, tuple) and len(result) > 0:
        result = result[0]
        
    if isinstance(result, list) and len(result) > 0:
        # Check if it has a 'text' attribute
        if hasattr(result[0], 'text'):
            return result[0].text
        return str(result[0])
    return str(result)

class BaseWorkerAgent:
    def __init__(self, name: str, allowed_servers: List[str], system_prompt: str):
        self.name = name
        self.allowed_servers = allowed_servers
        self.system_prompt = system_prompt

    async def execute_tool(self, server_name: str, tool_name: str, arguments: dict) -> Any:
        # Security Boundary Enforcement
        if server_name not in self.allowed_servers:
            raise PermissionError(
                f"Security Enforcement: Agent '{self.name}' denied access to MCP Server '{server_name}'."
            )
        return await call_mcp_tool(server_name, tool_name, arguments)

class TriageAgent(BaseWorkerAgent):
    def __init__(self):
        super().__init__(
            name="TriageAgent",
            allowed_servers=["analytics", "kb"],
            system_prompt="Assess patient triage priority using vitals and clinical symptoms."
        )

    async def evaluate_triage(self, symptoms: str, vitals: dict) -> dict:
        vitals_str = json.dumps(vitals)
        result_json = await self.execute_tool("analytics", "calculate_queue_priority", {"vitals_json": vitals_str, "symptoms": symptoms})
        return json.loads(result_json)

class DoctorCoordinationAgent(BaseWorkerAgent):
    def __init__(self):
        super().__init__(
            name="DoctorCoordinationAgent",
            allowed_servers=["db", "notify"],
            system_prompt="Coordinate physician assignments and verify schedules."
        )

    async def assign_doctor(self, specialization: str) -> dict:
        availability_res = await self.execute_tool("db", "check_doctor_availability", {"specialization": specialization})
        if "No available doctors" in availability_res:
            return {"success": False, "message": availability_res}
            
        doctors = json.loads(availability_res)
        assigned_doc = doctors[0] # Select first available doctor
        
        # Notify the doctor
        await self.execute_tool("notify", "send_internal_notification", {
            "recipient_role": "Doctor",
            "title": "URGENT: Patient Assigned",
            "body": f"You have been assigned to an emergency case. Please review the patient file immediately.",
            "priority": "Emergency"
        })
        
        return {
            "success": True,
            "doctor_id": assigned_doc["doctor_id"],
            "doctor_name": assigned_doc["name"]
        }

class BedManagementAgent(BaseWorkerAgent):
    def __init__(self):
        super().__init__(
            name="BedManagementAgent",
            allowed_servers=["db", "notify"],
            system_prompt="Manage room assignments and standard bed resources."
        )

    async def allocate_standard_bed(self, patient_id: int, room_type: str = "General Ward") -> dict:
        res = await self.execute_tool("db", "allocate_bed", {"patient_id": patient_id, "room_type": room_type})
        if "Error" in res:
            return {"success": False, "message": res}
        return {"success": True, "message": res}

class ICUResourceAgent(BaseWorkerAgent):
    def __init__(self):
        super().__init__(
            name="ICUResourceAgent",
            allowed_servers=["db", "analytics", "notify"],
            system_prompt="Monitor intensive care unit capacity and allocate ventilators."
        )

    async def allocate_icu(self, patient_id: int) -> dict:
        # Check utilization first
        stats_str = await self.execute_tool("analytics", "get_utilization_stats", {})
        stats = json.loads(stats_str)
        
        # High occupancy warning policy checkpoint
        if stats.get("icu_occupancy_percent", 0) >= 90.0:
            await self.execute_tool("notify", "send_internal_notification", {
                "recipient_role": "Admin",
                "title": "CRITICAL ICU OCCUPANCY WARNING",
                "body": f"ICU capacity is at {stats['icu_occupancy_percent']}%. Human Administrator review required.",
                "priority": "Emergency"
            })
            return {"success": False, "awaiting_approval": True, "message": "ICU capacity critical. Awaiting admin approval."}
            
        res = await self.execute_tool("db", "allocate_bed", {"patient_id": patient_id, "room_type": "ICU"})
        if "Error" in res:
            return {"success": False, "message": res}
            
        return {"success": True, "message": res}

class PharmacyAgent(BaseWorkerAgent):
    def __init__(self):
        super().__init__(
            name="PharmacyAgent",
            allowed_servers=["db", "notify"],
            system_prompt="Handle medicine reservations and check inventories."
        )

    async def reserve_cardiac_meds(self, patient_id: int) -> dict:
        # Reserve Nitroglycerin and Aspirin
        with Session(engine) as session:
            # We can write a custom database medicine reserve logic here
            from backend.models.models import Medicine, Inventory, MedicineReservation
            
            meds_to_reserve = ["Aspirin", "Nitroglycerin"]
            reservations = []
            
            for med_name in meds_to_reserve:
                med = session.exec(select(Medicine).where(Medicine.name == med_name)).first()
                if not med:
                    continue
                inv = session.exec(select(Inventory).where(Inventory.medicine_id == med.id)).first()
                if inv and inv.quantity_available > 0:
                    inv.quantity_available -= 1
                    res = MedicineReservation(
                        medicine_id=med.id,
                        patient_id=patient_id,
                        quantity=1,
                        status="Reserved"
                    )
                    session.add(inv)
                    session.add(res)
                    reservations.append(med_name)
                    
                    # Stock threshold warning
                    if inv.quantity_available <= inv.safety_stock_threshold:
                        await self.execute_tool("notify", "send_internal_notification", {
                            "recipient_role": "InventoryManager",
                            "title": f"LOW INVENTORY: {med_name}",
                            "body": f"Stock level for {med_name} has fallen to {inv.quantity_available} units.",
                            "priority": "Warning"
                        })
            session.commit()
            
        if len(reservations) == len(meds_to_reserve):
            return {"success": True, "message": f"Reserved emergency meds: {', '.join(reservations)}."}
        return {"success": False, "message": "Failed to reserve all critical cardiac medications due to low inventory."}

class LaboratoryAgent(BaseWorkerAgent):
    def __init__(self):
        super().__init__(
            name="LaboratoryAgent",
            allowed_servers=["db", "notify"],
            system_prompt="Schedule clinical laboratory tests and diagnostics."
        )

    async def schedule_stat_labs(self, patient_id: int) -> dict:
        with Session(engine) as session:
            from backend.models.models import Laboratory, LabTest
            from datetime import datetime, timedelta
            
            lab = session.exec(select(Laboratory).where(Laboratory.name == "Central Diagnostic Laboratory")).first()
            if not lab:
                return {"success": False, "message": "Central Diagnostic Laboratory not registered."}
                
            test1 = LabTest(
                patient_id=patient_id,
                lab_id=lab.id,
                test_type="ECG 12-Lead",
                priority="Stat",
                status="Pending",
                scheduled_at=datetime.utcnow()
            )
            test2 = LabTest(
                patient_id=patient_id,
                lab_id=lab.id,
                test_type="STAT Troponin Panel",
                priority="Stat",
                status="Pending",
                scheduled_at=datetime.utcnow()
            )
            session.add_all([test1, test2])
            session.commit()
            
        await self.execute_tool("notify", "send_internal_notification", {
            "recipient_role": "Nurse",
            "title": "STAT Labs Scheduled",
            "body": f"STAT ECG and Troponin panel scheduled for Patient ID {patient_id} in Central Lab.",
            "priority": "Emergency"
        })
        
        return {"success": True, "message": "STAT ECG and Troponin panel scheduled successfully."}

class NotificationAgent(BaseWorkerAgent):
    def __init__(self):
        super().__init__(
            name="NotificationAgent",
            allowed_servers=["notify"],
            system_prompt="Dispatch real-time alerts across channels."
        )

    async def send_alert(self, role: str, title: str, body: str, priority: str = "Info") -> str:
        return await self.execute_tool("notify", "send_internal_notification", {
            "recipient_role": role,
            "title": title,
            "body": body,
            "priority": priority
        })

    async def broadcast_emergency(self, msg: str) -> str:
        return await self.execute_tool("notify", "trigger_emergency_broadcast", {"message": msg})

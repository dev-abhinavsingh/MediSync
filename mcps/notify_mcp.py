import sys
import os
from typing import Optional
from mcp.server.fastmcp import FastMCP
from sqlmodel import Session, create_engine

# Adjust path to import models
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.models.models import Notification

DATABASE_URL = "sqlite:///c:/Users/Abhinav Singh/OneDrive/Desktop/medisync/medisync.db"
engine = create_engine(DATABASE_URL)

mcp = FastMCP("NotificationSystem")

@mcp.tool()
def send_internal_notification(recipient_role: str, title: str, body: str, priority: str = "Info") -> str:
    """Send an internal notification to a specific department/role (e.g. Doctor, Receptionist, Admin, Nurse)."""
    with Session(engine) as session:
        notif = Notification(
            recipient_role=recipient_role,
            title=title,
            body=body,
            priority=priority,
            is_read=False
        )
        session.add(notif)
        session.commit()
        return f"Notification successfully dispatched to '{recipient_role}' [Priority: {priority}]: '{title}'."

@mcp.tool()
def trigger_emergency_broadcast(message: str) -> str:
    """Broadcast an emergency alert to all staff consoles in the hospital."""
    with Session(engine) as session:
        # Create broadcast for 'All' staff roles
        notif = Notification(
            recipient_role="All",
            title="CRITICAL EMERGENCY ALERT",
            body=message,
            priority="Emergency",
            is_read=False
        )
        session.add(notif)
        session.commit()
        return f"Emergency broadcast successfully dispatched to all active consoles."

if __name__ == "__main__":
    mcp.run(transport="stdio")

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("KnowledgeBase")

SOPS = {
    "chest_pain": """# SOP-ED-001: Emergency Chest Pain (Myocardial Infarction) Response Protocol
1. Patient Registration: Immediately log patient details. Do not delay registration.
2. Triage Priority Assessment: Measure vitals. If chest pain is described with pressure, shortness of breath, or SpO2 < 90%, prioritize as ESI Level 1 (Resuscitation) or Level 2 (Emergent).
3. Medical Assignment: Instantly notify and assign an Emergency Cardiologist on duty.
4. ICU Bed Allocation: Query vacant ICU Beds. Reserve a bed with ventilator capacity immediately.
5. Pharmacy Ordering: Immediately order and reserve:
   - Aspirin (325 mg, chewed)
   - Nitroglycerin (0.4 mg sublingual)
   - Heparin (IV Bolus)
6. Lab Schedules: Order STAT Lab Tests:
   - Troponin Vitals Panel
   - 12-Lead Electrocardiogram (ECG)
7. Notify Staff: Dispatch real-time emergency push notification to all ED nurses and assigned cardiologist.
8. Dashboard logging: Write to active emergency board and compile audit logs.
""",
    "bed_allocation": """# POLICY-AD-102: Bed Allocation & Placement Policy
- General Ward: Assigned to stable patient recoveries.
- Semi-Private / Private: Assigned based on availability and patient insurance tier.
- ICU (Intensive Care Unit): Restricted to critically ill patients who require ventilator support or continuous monitoring (ESI Level 1 & 2).
- Bed release: Beds must be cleaned and set to 'Vacant' status within 30 minutes of patient discharge.
- Critical Occupancy: If ICU occupancy exceeds 90%, Supervisor Agent must suspend automatic assignments and route for Human Administrator Approval.
"""
}

@mcp.resource("kb://sops/chest_pain")
def get_chest_pain_sop() -> str:
    """Standard operating procedure for handling chest pain arrivals in the ER."""
    return SOPS["chest_pain"]

@mcp.resource("kb://policies/bed_allocation")
def get_bed_allocation_policy() -> str:
    """Standard hospital policy details regarding room types and allocation priorities."""
    return SOPS["bed_allocation"]

@mcp.tool()
def search_sop(query: str) -> str:
    """Search the hospital SOP directory for guidelines or protocols matching keywords."""
    query_lower = query.lower()
    matches = []
    for key, content in SOPS.items():
        if query_lower in key or query_lower in content.lower():
            matches.append(content)
            
    if not matches:
        return f"No SOP guidelines or policy documents found matching search term: '{query}'."
        
    return "\n\n=== Match ===\n\n".join(matches)

if __name__ == "__main__":
    mcp.run(transport="stdio")

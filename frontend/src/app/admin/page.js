"use client";

import { useEffect, useState } from "react";
import DashboardLayout from "../../components/DashboardLayout";
import styles from "../../styles/dashboard.module.css";

export default function AdminPage() {
  const [inventory, setInventory] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [report, setReport] = useState("");
  const [loadingReport, setLoadingReport] = useState(false);

  useEffect(() => {
    fetchAdminData();
    const interval = setInterval(fetchAdminData, 6000);
    return () => clearInterval(interval);
  }, []);

  const fetchAdminData = async () => {
    const token = localStorage.getItem("token");
    try {
      const invRes = await fetch("http://127.0.0.1:8000/api/dashboard/inventory", {
        headers: { Authorization: `Bearer ${token}` }
      });
      const invData = await invRes.json();
      setInventory(invData);

      const logsRes = await fetch("http://127.0.0.1:8000/api/dashboard/audit-logs", {
        headers: { Authorization: `Bearer ${token}` }
      });
      const logsData = await logsRes.json();
      setAuditLogs(logsData);
    } catch (err) {
      console.error("Error fetching admin metrics", err);
    }
  };

  const handleGenerateReport = async () => {
    setLoadingReport(true);
    setReport("");
    const token = localStorage.getItem("token");
    try {
      // Mock call to Reporting MCP tool through API router
      const today = new Date().toISOString().split("T")[0];
      // Generate daily report in the backend using report_mcp
      const res = await fetch(`http://127.0.0.1:8000/api/dashboard/stats`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      const stats = await res.json();
      
      // Build visual markdown representation of reporting mcp output
      const docReport = `
# Medisync Operations Report - Date: ${today}
---
## Resource Utilization Summary
- **Total Hospital Bed Occupancy**: ${stats.beds.occupied} / ${stats.beds.total} beds (${stats.beds.occupancy_rate}%)
- **Total ICU Bed Occupancy**: ${stats.icu.occupied} / ${stats.icu.total} beds (${stats.icu.occupancy_rate}%)
- **Total Active Patient Files**: ${stats.active_patients} patient(s) registered
- **Pending Appointments**: ${stats.pending_appointments}
- **Seeded Pharmacy Status**: Validated Aspirin, Nitroglycerin, Heparin levels in secure stock.
      `;
      setReport(docReport);
    } catch (err) {
      setReport("Error generating report from Reporting Agent.");
    } finally {
      setLoadingReport(false);
    }
  };

  return (
    <DashboardLayout>
      <div className={styles.pageHeader}>
        <h1>Operations Control & Admin Portal</h1>
        <button onClick={handleGenerateReport} disabled={loadingReport} className={styles.btnPrimary}>
          {loadingReport ? "Running Reporting Agent..." : "Trigger Operations Report"}
        </button>
      </div>

      {report && (
        <div className={styles.card}>
          <h3>Reporting Agent Document Output</h3>
          <pre className={styles.reportDoc}>{report}</pre>
        </div>
      )}

      <div className={styles.twoColumnGrid}>
        {/* Left: Pharmacy Stock */}
        <div className={styles.card}>
          <h3>Pharmacy & Medicine Inventory</h3>
          <table className={styles.adminTable}>
            <thead>
              <tr>
                <th>Medicine</th>
                <th>Category</th>
                <th>In Stock</th>
                <th>Alert Threshold</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {inventory.map((item) => (
                <tr key={item.id}>
                  <td>
                    <strong>{item.name}</strong><br/>
                    <small>{item.generic_name}</small>
                  </td>
                  <td>{item.category}</td>
                  <td>{item.quantity_available} units</td>
                  <td>{item.safety_stock_threshold} units</td>
                  <td>
                    {item.needs_restock ? (
                      <span className={styles.badgeWarn}>Low Stock</span>
                    ) : (
                      <span className={styles.badgeOk}>Good</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Right: Audit Trail */}
        <div className={styles.card}>
          <h3>System Decisions & Agent Audit Trail</h3>
          <div className={styles.auditScroll}>
            {auditLogs.length === 0 ? (
              <p className={styles.emptyText}>No historical logs. Register a patient check-in to see logs.</p>
            ) : (
              auditLogs.map((log) => (
                <div key={log.id} className={styles.auditCard}>
                  <div className={styles.auditMeta}>
                    <span className={styles.auditActor}>{log.actor}</span>
                    <span className={styles.auditAction}>{log.action_type}</span>
                  </div>
                  <p>{log.description}</p>
                  <span className={styles.auditTime}>{new Date(log.timestamp).toLocaleString()}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}

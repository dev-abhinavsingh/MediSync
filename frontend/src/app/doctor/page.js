"use client";

import { useState, useEffect } from "react";
import DashboardLayout from "../../components/DashboardLayout";
import styles from "../../styles/dashboard.module.css";

export default function DoctorPage() {
  const [workflows, setWorkflows] = useState([]);
  const [activeWorkflow, setActiveWorkflow] = useState(null);
  const [loading, setLoading] = useState(false);
  const [approving, setApproving] = useState(false);

  useEffect(() => {
    fetchWorkflows();
    
    // Set up auto-refresh timer to poll active workflows every 5 seconds
    const interval = setInterval(fetchWorkflows, 5000);
    return () => clearInterval(interval);
  }, []);

  const fetchWorkflows = async () => {
    const token = localStorage.getItem("token");
    try {
      const res = await fetch("http://127.0.0.1:8000/api/workflows", {
        headers: { Authorization: `Bearer ${token}` }
      });
      const data = await res.json();
      setWorkflows(data);
    } catch (err) {
      console.error("Error fetching workflows", err);
    }
  };

  const selectWorkflow = async (id) => {
    setLoading(true);
    const token = localStorage.getItem("token");
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/workflows/${id}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      const data = await res.json();
      setActiveWorkflow(data);
    } catch (err) {
      console.error("Error fetching workflow details", err);
    } finally {
      setLoading(false);
    }
  };

  const handleApprove = async (workflowId, taskId) => {
    setApproving(true);
    const token = localStorage.getItem("token");
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/workflows/${workflowId}/approve/${taskId}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` }
      });
      if (res.ok) {
        // Refresh details
        await selectWorkflow(workflowId);
        fetchWorkflows();
      }
    } catch (err) {
      console.error("Error approving task", err);
    } finally {
      setApproving(false);
    }
  };

  return (
    <DashboardLayout>
      <div className={styles.pageHeader}>
        <h1>Physician Clinical Console</h1>
      </div>

      <div className={styles.twoColumnGrid}>
        {/* Left Side: Active Workflow Instances */}
        <div className={styles.card}>
          <h3>Active Operations Workflows</h3>
          <div className={styles.workflowList}>
            {workflows.length === 0 ? (
              <p className={styles.emptyText}>No active patient workflows found.</p>
            ) : (
              workflows.map((w) => (
                <div 
                  key={w.id} 
                  className={`${styles.workflowItem} ${activeWorkflow?.workflow?.id === w.id ? styles.workflowItemActive : ""}`}
                  onClick={() => selectWorkflow(w.id)}
                >
                  <div className={styles.wfMeta}>
                    <span className={styles.wfId}>{w.id}</span>
                    <span className={`${styles.statusPill} ${styles[`status-${w.status}`]}`}>{w.status}</span>
                  </div>
                  <h4>{w.workflow_type}</h4>
                  <span className={styles.wfTime}>Started: {new Date(w.started_at).toLocaleTimeString()}</span>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right Side: Detailed Workflow Progression & Human Approvals */}
        <div className={styles.card}>
          {loading ? (
            <p className={styles.loadingText}>Fetching case details...</p>
          ) : activeWorkflow ? (
            <div className={styles.caseDetails}>
              <div className={styles.caseHeader}>
                <h2>Case Detail: {activeWorkflow.workflow.id}</h2>
                <span className={`${styles.statusPill} ${styles[`status-${activeWorkflow.workflow.status}`]}`}>
                  {activeWorkflow.workflow.status}
                </span>
              </div>

              {activeWorkflow.patient && (
                <div className={styles.patientSnapshot}>
                  <h3>Patient: {activeWorkflow.patient.first_name} {activeWorkflow.patient.last_name}</h3>
                  <p><strong>DOB:</strong> {activeWorkflow.patient.date_of_birth} | <strong>Gender:</strong> {activeWorkflow.patient.gender}</p>
                  <p><strong>Medical History:</strong> {activeWorkflow.patient.medical_history || "None reported"}</p>
                </div>
              )}

              <div className={styles.taskProgression}>
                <h3>Agent Task Actions</h3>
                <div className={styles.taskList}>
                  {activeWorkflow.tasks.map((task) => (
                    <div key={task.id} className={`${styles.taskItem} ${styles[`task-${task.status.replace(" ", "-")}`]}`}>
                      <div className={styles.taskTop}>
                        <h4>{task.assigned_agent}</h4>
                        <span className={`${styles.taskStatus} ${styles[`status-${task.status.replace(" ", "-")}`]}`}>{task.status}</span>
                      </div>
                      <p>{task.task_description}</p>
                      
                      {/* Check if awaiting human approval */}
                      {task.status === "Awaiting Approval" && (
                        <div className={styles.approvalAction}>
                          <p className={styles.approvalWarning}>⚠️ Critical safety threshold reached. Requires physician override validation.</p>
                          <button 
                            onClick={() => handleApprove(activeWorkflow.workflow.id, task.id)}
                            disabled={approving}
                            className={styles.btnApprove}
                          >
                            {approving ? "Authorizing Overrides..." : "Manually Authorize Assignment"}
                          </button>
                        </div>
                      )}
                      
                      {task.output_data && (
                        <pre className={styles.taskOutput}>
                          {JSON.stringify(JSON.parse(task.output_data), null, 2)}
                        </pre>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <p className={styles.selectCasePrompt}>Select a patient workflow from the left panel to review task stages, vitals, and issue clearances.</p>
          )}
        </div>
      </div>
    </DashboardLayout>
  );
}

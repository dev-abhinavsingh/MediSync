"use client";

import { useState } from "react";
import DashboardLayout from "../../components/DashboardLayout";
import styles from "../../styles/dashboard.module.css";

export default function ReceptionPage() {
  const [form, setForm] = useState({
    first_name: "",
    last_name: "",
    date_of_birth: "",
    gender: "Male",
    phone_number: "",
    emergency_contact: "",
    emergency_phone: "",
    medical_history: "",
    symptoms: "",
    systolic_bp: 120,
    diastolic_bp: 80,
    heart_rate: 75,
    respiratory_rate: 16,
    spo2: 98,
    temperature: 36.6,
  });

  const [loading, setLoading] = useState(false);
  const [successMsg, setSuccessMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({
      ...prev,
      [name]: name.endsWith("_bp") || ["heart_rate", "respiratory_rate", "spo2"].includes(name)
        ? parseInt(value) || 0
        : name === "temperature"
        ? parseFloat(value) || 36.6
        : value,
    }));
  };

  const handleQuickChestPain = () => {
    // Autopopulate chest pain vitals for testing Milestone 3 & 4
    setForm((prev) => ({
      ...prev,
      first_name: "Arthur",
      last_name: "Dent",
      date_of_birth: "1972-10-12",
      gender: "Male",
      phone_number: "555-0199",
      emergency_contact: "Trillian",
      emergency_phone: "555-0211",
      medical_history: "Mild hypertension",
      symptoms: "Severe pressure chest pain, tightness radiating down left arm, shortness of breath",
      systolic_bp: 145,
      diastolic_bp: 95,
      heart_rate: 102,
      respiratory_rate: 22,
      spo2: 89, // Low oxygen trigger
      temperature: 37.1
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setSuccessMsg("");
    setErrorMsg("");

    const token = localStorage.getItem("token");

    const payload = {
      first_name: form.first_name,
      last_name: form.last_name,
      date_of_birth: form.date_of_birth,
      gender: form.gender,
      phone_number: form.phone_number || null,
      emergency_contact: form.emergency_contact || null,
      emergency_phone: form.emergency_phone || null,
      medical_history: form.medical_history || null,
      symptoms: form.symptoms,
      vitals: {
        systolic_bp: form.systolic_bp,
        diastolic_bp: form.diastolic_bp,
        heart_rate: form.heart_rate,
        respiratory_rate: form.respiratory_rate,
        spo2: form.spo2,
        temperature: form.temperature
      }
    };

    try {
      const res = await fetch("http://127.0.0.1:8000/api/workflows/register", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        throw new Error("Failed to register patient");
      }

      const result = await res.json();
      setSuccessMsg(`Workflow ${result.workflow_id} started successfully! Active agents are coordinating resources.`);
      
      // Reset basic form fields
      setForm({
        first_name: "",
        last_name: "",
        date_of_birth: "",
        gender: "Male",
        phone_number: "",
        emergency_contact: "",
        emergency_phone: "",
        medical_history: "",
        symptoms: "",
        systolic_bp: 120,
        diastolic_bp: 80,
        heart_rate: 75,
        respiratory_rate: 16,
        spo2: 98,
        temperature: 36.6,
      });
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <DashboardLayout>
      <div className={styles.pageHeader}>
        <h1>Patient Intake & Triage Registration</h1>
        <button onClick={handleQuickChestPain} className={styles.btnSecondary}>
          Load Demo: Chest Pain Emergency
        </button>
      </div>

      {successMsg && <div className={styles.successBox}>{successMsg}</div>}
      {errorMsg && <div className={styles.errorBox}>{errorMsg}</div>}

      <form onSubmit={handleSubmit} className={styles.gridForm}>
        <section className={styles.formSection}>
          <h3>Demographics</h3>
          <div className={styles.formRow}>
            <div className={styles.inputCell}>
              <label>First Name</label>
              <input type="text" name="first_name" value={form.first_name} onChange={handleChange} required />
            </div>
            <div className={styles.inputCell}>
              <label>Last Name</label>
              <input type="text" name="last_name" value={form.last_name} onChange={handleChange} required />
            </div>
          </div>
          <div className={styles.formRow}>
            <div className={styles.inputCell}>
              <label>Date of Birth</label>
              <input type="date" name="date_of_birth" value={form.date_of_birth} onChange={handleChange} required />
            </div>
            <div className={styles.inputCell}>
              <label>Gender</label>
              <select name="gender" value={form.gender} onChange={handleChange}>
                <option>Male</option>
                <option>Female</option>
                <option>Other</option>
              </select>
            </div>
          </div>
          <div className={styles.formRow}>
            <div className={styles.inputCell}>
              <label>Phone Number</label>
              <input type="text" name="phone_number" value={form.phone_number} onChange={handleChange} />
            </div>
            <div className={styles.inputCell}>
              <label>Emergency Contact Name</label>
              <input type="text" name="emergency_contact" value={form.emergency_contact} onChange={handleChange} />
            </div>
          </div>
          <div className={styles.formRow}>
            <div className={styles.inputCell}>
              <label>Emergency Phone</label>
              <input type="text" name="emergency_phone" value={form.emergency_phone} onChange={handleChange} />
            </div>
            <div className={styles.inputCell}>
              <label>Known Medical History</label>
              <textarea name="medical_history" value={form.medical_history} onChange={handleChange} rows="2" />
            </div>
          </div>
        </section>

        <section className={styles.formSection}>
          <h3>Vitals & Presenting Symptoms</h3>
          <div className={styles.inputCell}>
            <label>Symptoms / Chief Complaint</label>
            <textarea name="symptoms" value={form.symptoms} onChange={handleChange} required placeholder="Describe pain, symptoms or injuries..." rows="3" />
          </div>

          <div className={styles.vitalsGrid}>
            <div className={styles.vitalCell}>
              <label>Systolic BP (mmHg)</label>
              <input type="number" name="systolic_bp" value={form.systolic_bp} onChange={handleChange} />
            </div>
            <div className={styles.vitalCell}>
              <label>Diastolic BP (mmHg)</label>
              <input type="number" name="diastolic_bp" value={form.diastolic_bp} onChange={handleChange} />
            </div>
            <div className={styles.vitalCell}>
              <label>Heart Rate (BPM)</label>
              <input type="number" name="heart_rate" value={form.heart_rate} onChange={handleChange} />
            </div>
            <div className={styles.vitalCell}>
              <label>Resp Rate (br/m)</label>
              <input type="number" name="respiratory_rate" value={form.respiratory_rate} onChange={handleChange} />
            </div>
            <div className={styles.vitalCell}>
              <label>SpO2 (%)</label>
              <input type="number" name="spo2" value={form.spo2} onChange={handleChange} />
            </div>
            <div className={styles.vitalCell}>
              <label>Temp (°C)</label>
              <input type="number" step="0.1" name="temperature" value={form.temperature} onChange={handleChange} />
            </div>
          </div>

          <button type="submit" disabled={loading} className={styles.btnPrimary}>
            {loading ? "Registering & Initiating Agents..." : "Submit Registration Check-In"}
          </button>
        </section>
      </form>
    </DashboardLayout>
  );
}

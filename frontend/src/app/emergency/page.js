"use client";

import { useEffect, useState } from "react";
import DashboardLayout from "../../components/DashboardLayout";
import styles from "../../styles/dashboard.module.css";

export default function EmergencyPage() {
  const [resources, setResources] = useState(null);
  const [stats, setStats] = useState(null);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 5000);
    return () => clearInterval(interval);
  }, []);

  const fetchData = async () => {
    const token = localStorage.getItem("token");
    try {
      const statsRes = await fetch("http://127.0.0.1:8000/api/dashboard/stats", {
        headers: { Authorization: `Bearer ${token}` }
      });
      const statsData = await statsRes.json();
      setStats(statsData);

      const resRes = await fetch("http://127.0.0.1:8000/api/dashboard/resources", {
        headers: { Authorization: `Bearer ${token}` }
      });
      const resData = await resRes.json();
      setResources(resData);
    } catch (err) {
      console.error("Error fetching resource status", err);
    }
  };

  return (
    <DashboardLayout>
      <div className={styles.pageHeader}>
        <h1>Emergency Operations & ICU Fleet Command</h1>
      </div>

      {stats && (
        <div className={styles.statsRow}>
          <div className={styles.statCard}>
            <h3>Total Occupancy</h3>
            <div className={styles.statVal}>{stats.beds.occupancy_rate}%</div>
            <p>{stats.beds.occupied} / {stats.beds.total} Beds Filled</p>
          </div>
          <div className={styles.statCard}>
            <h3>ICU Utilization</h3>
            <div className={styles.statVal}>{stats.icu.occupancy_rate}%</div>
            <p>{stats.icu.occupied} / {stats.icu.total} Critical Beds Filled</p>
          </div>
          <div className={styles.statCard}>
            <h3>Doctors On-Duty</h3>
            <div className={styles.statVal}>{stats.doctors.available}</div>
            <p>Available for emergency assignment</p>
          </div>
        </div>
      )}

      <div className={styles.twoColumnGrid}>
        {/* Left Column: Beds map */}
        <div className={styles.card}>
          <h3>Hospital Bed Ward Allocation Map</h3>
          <div className={styles.bedsGrid}>
            {resources?.beds.map((b) => (
              <div key={b.id} className={`${styles.bedNode} ${styles[`bed-${b.status}`]}`}>
                <div className={styles.bedHeader}>
                  <span className={styles.bedNum}>{b.bed_number}</span>
                  <span className={styles.bedRoomType}>{b.room_type}</span>
                </div>
                <div className={styles.bedLoc}>Room: {b.room_number}</div>
                <div className={styles.bedStatusText}>{b.status}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Right Column: Ambulances */}
        <div className={styles.card}>
          <h3>Ambulance Dispatch Control</h3>
          <div className={styles.ambulanceList}>
            {/* Seeded mock ambulance rows */}
            <div className={styles.ambulanceCard}>
              <div className={styles.ambHeader}>
                <h4>Vehicle: AMB-01</h4>
                <span className={`${styles.statusPill} ${styles.status-Available}`}>Active - Available</span>
              </div>
              <p><strong>Operator:</strong> John Doe</p>
              <p><strong>Current Location:</strong> ER Bay 1</p>
              <p><strong>ETA to Site:</strong> 0 mins</p>
            </div>

            <div className={styles.ambulanceCard}>
              <div className={styles.ambHeader}>
                <h4>Vehicle: AMB-02</h4>
                <span className={`${styles.statusPill} ${styles.status-Dispatched}`}>Dispatched - Call</span>
              </div>
              <p><strong>Operator:</strong> Jane Smith</p>
              <p><strong>Current Location:</strong> Sector 5 Station</p>
              <p><strong>ETA to Site:</strong> 15 mins</p>
            </div>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}

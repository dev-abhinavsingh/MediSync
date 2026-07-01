"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import styles from "../styles/dashboard.module.css";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      const response = await fetch("http://127.0.0.1:8000/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });

      if (!response.ok) {
        throw new Error("Invalid username or password");
      }

      const data = await response.json();
      localStorage.setItem("token", data.access_token);
      localStorage.setItem("role", data.role);
      localStorage.setItem("userName", data.user_name);

      // Route based on role
      if (data.role === "Receptionist") {
        router.push("/reception");
      } else if (data.role === "Doctor") {
        router.push("/doctor");
      } else if (data.role === "Admin") {
        router.push("/admin");
      } else {
        router.push("/emergency");
      }
    } catch (err) {
      setError(err.message || "Something went wrong. Is the server running?");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={styles.loginContainer}>
      <div className={styles.loginCard}>
        <div className={styles.loginHeader}>
          <div className={styles.logoBadge}>M</div>
          <h1>MEDISYNC</h1>
          <p>Hospital AI Operations Agent System</p>
        </div>

        <form onSubmit={handleSubmit} className={styles.loginForm}>
          {error && <div className={styles.errorMessage}>{error}</div>}
          
          <div className={styles.formGroup}>
            <label htmlFor="email">Staff Email</label>
            <input
              id="email"
              type="email"
              placeholder="e.g. doctor@medisync.local"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div className={styles.formGroup}>
            <label htmlFor="password">Password</label>
            <input
              id="password"
              type="password"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          <button type="submit" className={styles.loginButton} disabled={loading}>
            {loading ? "Authenticating..." : "Sign In to Console"}
          </button>
        </form>

        <div className={styles.loginFooter}>
          <p>Mock logins for demo:</p>
          <ul>
            <li><code>reception@medisync.local / password123</code> (Receptionist)</li>
            <li><code>dr.jenkins@medisync.local / password123</code> (Doctor)</li>
            <li><code>admin@medisync.local / password123</code> (Admin)</li>
          </ul>
        </div>
      </div>
    </div>
  );
}

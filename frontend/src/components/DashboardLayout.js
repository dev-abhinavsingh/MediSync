"use client";

import { useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import Link from "next/link";
import styles from "../styles/layout.module.css";

export default function DashboardLayout({ children }) {
  const router = useRouter();
  const pathname = usePathname();
  const [userName, setUserName] = useState("Staff");
  const [userRole, setUserRole] = useState("");
  const [notifications, setNotifications] = useState([]);
  const [socket, setSocket] = useState(null);

  useEffect(() => {
    // Check local auth
    const token = localStorage.getItem("token");
    const role = localStorage.getItem("role");
    const name = localStorage.getItem("userName");

    if (!token) {
      router.push("/");
      return;
    }

    setUserName(name || "Staff User");
    setUserRole(role || "Guest");

    // Fetch initial notifications
    fetch("http://127.0.0.1:8000/api/dashboard/notifications", {
      headers: { Authorization: `Bearer ${token}` }
    })
      .then((res) => res.json())
      .then((data) => setNotifications(data))
      .catch((err) => console.error("Error fetching notifications", err));

    // Connect WebSocket
    const ws = new WebSocket("ws://127.0.0.1:8000/api/ws");
    ws.onopen = () => {
      console.log("[WS] Connected to Medisync Bus");
    };

    ws.onmessage = (event) => {
      if (event.data === "pong") return;
      try {
        const msg = JSON.parse(event.data);
        console.log("[WS] Received Event:", msg);

        if (msg.event_type === "TASK_UPDATE" || msg.event_type === "AUDIT_LOG") {
          // Push new task updates or audit logs directly to dashboard notifications
          const newNotif = {
            id: Date.now(),
            title: msg.event_type === "TASK_UPDATE" ? `[Agent Task] ${msg.data.status}` : `[Audit] ${msg.data.actor}`,
            body: msg.event_type === "TASK_UPDATE" ? `${msg.data.assigned_agent}: ${msg.data.task_description}` : msg.data.description,
            priority: msg.data.status === "Failed" || msg.data.status === "Awaiting Approval" ? "Emergency" : "Info",
            created_at: new Date().toISOString(),
            is_read: false
          };
          setNotifications((prev) => [newNotif, ...prev]);
        }
      } catch (e) {
        console.error("Error parsing WS message", e);
      }
    };

    ws.onclose = () => {
      console.log("[WS] Disconnected from Medisync Bus");
    };

    setSocket(ws);

    return () => {
      if (ws) ws.close();
    };
  }, [router]);

  const handleLogout = () => {
    localStorage.clear();
    router.push("/");
  };

  const navLinks = [
    { href: "/reception", label: "Reception Console", roles: ["Admin", "Receptionist"] },
    { href: "/doctor", label: "Doctor Console", roles: ["Admin", "Doctor"] },
    { href: "/emergency", label: "Emergency & ICU", roles: ["Admin", "Doctor", "EmergencyControl", "Receptionist"] },
    { href: "/admin", label: "Operations Admin", roles: ["Admin"] }
  ];

  return (
    <div className={styles.container}>
      <header className={styles.navbar}>
        <div className={styles.logoSec}>
          <div className={styles.logoSecBadge}>M</div>
          <h2>MEDISYNC</h2>
        </div>
        <div className={styles.userSec}>
          <span className={styles.roleBadge}>{userRole}</span>
          <span className={styles.userName}>{userName}</span>
          <button className={styles.logoutBtn} onClick={handleLogout}>Log Out</button>
        </div>
      </header>

      <div className={styles.mainLayout}>
        <aside className={styles.sidebar}>
          <nav className={styles.navMenu}>
            <h3>Modules</h3>
            {navLinks.map((link) => {
              if (userRole && !link.roles.includes(userRole)) return null;
              const isActive = pathname === link.href;
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  className={`${styles.navItem} ${isActive ? styles.navItemActive : ""}`}
                >
                  {link.label}
                </Link>
              );
            })}
          </nav>

          <div className={styles.notificationFeed}>
            <h3>Live Agent Notification Log</h3>
            <div className={styles.notificationScroll}>
              {notifications.length === 0 ? (
                <p className={styles.emptyFeed}>No updates yet. Start a patient registration to see agent workflows stream.</p>
              ) : (
                notifications.map((n) => (
                  <div key={n.id} className={`${styles.notifCard} ${styles[`priority-${n.priority}`]}`}>
                    <h4>{n.title}</h4>
                    <p>{n.body}</p>
                    <span>{new Date(n.created_at).toLocaleTimeString()}</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </aside>

        <main className={styles.content}>
          {children}
        </main>
      </div>
    </div>
  );
}

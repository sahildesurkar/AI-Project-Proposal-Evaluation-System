/**
 * components/Navbar.jsx
 * ──────────────────────
 * Top navigation bar with role-based navigation links,
 * department/section badge, user info, and logout.
 */

import { Link, useLocation } from "react-router-dom";
import { LogOut, Brain, Shield, Users, FileText, CheckCircle2 } from "lucide-react";
import { useAuth } from "../context/AuthContext";

const roleBadgeClass = {
  student: "badge badge-blue",
  faculty: "badge badge-purple",
  hod:     "badge badge-green",
  admin:   "badge badge-gray",
};

export default function Navbar() {
  const { user, logout } = useAuth();
  const location = useLocation();

  const isActive = (path) => location.pathname === path;

  return (
    <nav style={{
      background: "#fff",
      borderBottom: "1px solid var(--border)",
      padding: "0 1.5rem",
      height: "64px",
      display: "flex",
      alignItems: "center",
      justifyContent: "space-between",
      position: "sticky",
      top: 0,
      zIndex: 100,
      boxShadow: "var(--shadow)",
    }}>
      {/* Brand & Nav Links */}
      <div style={{ display: "flex", alignItems: "center", gap: "1.75rem" }}>
        <Link to="/" style={{ display: "flex", alignItems: "center", gap: "0.6rem", textDecoration: "none" }}>
          <Brain size={24} color="var(--primary)" />
          <div>
            <span style={{ fontWeight: 700, fontSize: "1.05rem", color: "var(--text)" }}>
              SimilarityCheck
            </span>
            <span style={{ display: "block", fontSize: "0.72rem", color: "var(--text-muted)", marginTop: "-2px" }}>
              College Project Evaluation
            </span>
          </div>
        </Link>

        {/* Navigation links based on role */}
        {user && (
          <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
            {user.role === "student" && (
              <>
                <Link
                  to="/student/dashboard"
                  className={`btn ${isActive("/student/dashboard") ? "btn-primary" : "btn-ghost"}`}
                  style={{ fontSize: "0.85rem", padding: "0.4rem 0.8rem" }}
                >
                  <FileText size={15} /> My Dashboard
                </Link>
                <Link
                  to="/student/submit"
                  className={`btn ${isActive("/student/submit") ? "btn-primary" : "btn-ghost"}`}
                  style={{ fontSize: "0.85rem", padding: "0.4rem 0.8rem" }}
                >
                  Submit Synopsis PDF
                </Link>
              </>
            )}

            {user.role === "faculty" && (
              <>
                <Link
                  to="/faculty/dashboard"
                  className={`btn ${isActive("/faculty/dashboard") ? "btn-primary" : "btn-ghost"}`}
                  style={{ fontSize: "0.85rem", padding: "0.4rem 0.8rem" }}
                >
                  <CheckCircle2 size={15} /> Faculty Review Queue
                </Link>
              </>
            )}

            {user.role === "hod" && (
              <>
                <Link
                  to="/hod/dashboard"
                  className={`btn ${isActive("/hod/dashboard") ? "btn-primary" : "btn-ghost"}`}
                  style={{ fontSize: "0.85rem", padding: "0.4rem 0.8rem" }}
                >
                  <Shield size={15} /> HOD Console
                </Link>
              </>
            )}

            {user.role === "admin" && (
              <>
                <Link
                  to="/admin/dashboard"
                  className={`btn ${isActive("/admin/dashboard") ? "btn-primary" : "btn-ghost"}`}
                  style={{ fontSize: "0.85rem", padding: "0.4rem 0.8rem" }}
                >
                  <Shield size={15} /> Admin Console
                </Link>
                <Link
                  to="/faculty/dashboard"
                  className={`btn ${isActive("/faculty/dashboard") ? "btn-primary" : "btn-ghost"}`}
                  style={{ fontSize: "0.85rem", padding: "0.4rem 0.8rem" }}
                >
                  <Users size={15} /> Faculty View
                </Link>
              </>
            )}
          </div>
        )}
      </div>

      {/* User Info + Department Badge + Logout */}
      {user && (
        <div style={{ display: "flex", alignItems: "center", gap: "0.9rem" }}>
          {/* Department / Section context pill */}
          {user.department_code && (
            <span className="badge badge-purple" style={{ fontSize: "0.78rem" }}>
              {user.department_code} {user.section_name ? `• ${user.section_name}` : ""}
            </span>
          )}

          <div style={{ textAlign: "right", lineHeight: 1.2 }}>
            <span style={{ fontSize: "0.88rem", fontWeight: 600, color: "var(--text)", display: "block" }}>
              {user.name}
            </span>
            <span style={{ fontSize: "0.72rem", color: "var(--text-muted)" }}>
              {user.role === "hod"
                ? `HOD • ${user.hod_code || ""}`
                : user.role === "faculty"
                ? `FACULTY • ${user.permission_level === "department" ? "All Sections" : user.section_name || "Section"}`
                : user.role === "student"
                ? `STUDENT • ${user.usn || ""}`
                : user.role.toUpperCase()}
            </span>
          </div>

          <button
            className="btn btn-outline"
            onClick={logout}
            title="Log out"
            style={{ padding: "0.4rem 0.75rem", fontSize: "0.82rem" }}
          >
            <LogOut size={15} />
            <span>Logout</span>
          </button>
        </div>
      )}
    </nav>
  );
}

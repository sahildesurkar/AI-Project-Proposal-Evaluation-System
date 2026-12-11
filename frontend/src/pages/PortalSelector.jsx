/**
 * pages/PortalSelector.jsx
 * ────────────────────────
 * Main Landing and Portal Selection Page:
 * Gives direct, separate one-click access to:
 *   1. Student Portal (/student/login)
 *   2. Faculty Portal (/faculty/login)
 *   3. HOD Portal (/hod/login)
 */

import { Link } from "react-router-dom";
import { Brain, GraduationCap, Award, ShieldCheck, ArrowRight } from "lucide-react";

export default function PortalSelector() {
  return (
    <div style={styles.wrapper}>
      {/* Brand Header */}
      <div style={styles.header}>
        <div style={styles.logoBadge}>
          <Brain size={36} color="#2563eb" />
        </div>
        <h1 style={styles.mainTitle}>AI-Powered Project Proposal Evaluation</h1>
        <p style={styles.subtitle}>
          Sentence-BERT & Cosine Similarity Detection with Department-Wide FIFO Queues
        </p>
      </div>

      {/* 3 Portal Cards */}
      <div style={styles.grid}>

        {/* Student Portal Card */}
        <div style={styles.card}>
          <div style={{ ...styles.iconCircle, background: "#dbeafe" }}>
            <GraduationCap size={32} color="#2563eb" />
          </div>
          <h2 style={styles.cardTitle}>Student Portal</h2>
          <p style={styles.cardDesc}>
            Upload synopsis PDFs, verify structured extraction, run AI similarity checks, and track review status.
          </p>
          <div style={styles.actionArea}>
            <Link to="/student/login" style={{ ...styles.btn, background: "#2563eb" }}>
              Student Sign In <ArrowRight size={16} />
            </Link>
            <Link to="/register" style={styles.subLink}>
              New Student? Register with OTP
            </Link>
          </div>
        </div>

        {/* Faculty Portal Card */}
        <div style={styles.card}>
          <div style={{ ...styles.iconCircle, background: "#d1fae5" }}>
            <Award size={32} color="#059669" />
          </div>
          <h2 style={styles.cardTitle}>Faculty Portal</h2>
          <p style={styles.cardDesc}>
            Review pending department proposals in strict FIFO order, inspect AI similarity reports, and submit decisions.
          </p>
          <div style={styles.actionArea}>
            <Link to="/faculty/login" style={{ ...styles.btn, background: "#059669" }}>
              Faculty Sign In <ArrowRight size={16} />
            </Link>
            <span style={styles.note}>Independent Faculty Credentials</span>
          </div>
        </div>

        {/* HOD Portal Card */}
        <div style={styles.card}>
          <div style={{ ...styles.iconCircle, background: "#ede9fe" }}>
            <ShieldCheck size={32} color="#7c3aed" />
          </div>
          <h2 style={styles.cardTitle}>HOD Portal</h2>
          <p style={styles.cardDesc}>
            Department governance, audit review logs, monitor FIFO queues, view students & faculty, and analytics.
          </p>
          <div style={styles.actionArea}>
            <Link to="/hod/login" style={{ ...styles.btn, background: "#7c3aed" }}>
              HOD Sign In <ArrowRight size={16} />
            </Link>
            <span style={styles.note}>Department Head Access</span>
          </div>
        </div>
      </div>

      {/* Technical Banner */}
      <div style={styles.techBanner}>
        {/* <span>AI Engine: <strong>Sentence-BERT (all-MiniLM-L6-v2)</strong></span> */}
        <span>•</span>
        <span>Rejection Threshold: <strong>≥ 60.0% Similarity</strong></span>
        <span>•</span>
        <span>FIFO Queue Order: <strong>Department Isolated</strong></span>
      </div>
    </div>
  );
}

const styles = {
  wrapper: {
    minHeight: "100vh",
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    padding: "2.5rem 1.5rem",
    background: "linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%)",
  },
  header: {
    textAlign: "center",
    maxWidth: "680px",
    marginBottom: "2.5rem",
  },
  logoBadge: {
    width: "64px",
    height: "64px",
    borderRadius: "16px",
    background: "#eff6ff",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    margin: "0 auto 1.25rem auto",
    border: "1px solid #bfdbfe",
    boxShadow: "0 4px 12px rgba(37,99,235,0.12)",
  },
  mainTitle: {
    fontSize: "2rem",
    fontWeight: "800",
    color: "#0f172a",
    margin: "0 0 0.5rem 0",
    letterSpacing: "-0.02em",
  },
  subtitle: {
    fontSize: "0.98rem",
    color: "#64748b",
    margin: 0,
    lineHeight: "1.5",
  },
  grid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(280px, 340px))",
    gap: "1.5rem",
    width: "100%",
    maxWidth: "1100px",
    justifyContent: "center",
    marginBottom: "2.5rem",
  },
  card: {
    background: "#fff",
    borderRadius: "16px",
    padding: "2rem",
    boxShadow: "0 10px 25px -5px rgba(0,0,0,0.05), 0 8px 10px -6px rgba(0,0,0,0.03)",
    border: "1px solid #e2e8f0",
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    textAlign: "center",
    transition: "transform 0.2s ease, box-shadow 0.2s ease",
  },
  iconCircle: {
    width: "60px",
    height: "60px",
    borderRadius: "50%",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    marginBottom: "1.25rem",
  },
  cardTitle: {
    fontSize: "1.3rem",
    fontWeight: "700",
    color: "#0f172a",
    margin: "0 0 0.5rem 0",
  },
  cardDesc: {
    fontSize: "0.86rem",
    color: "#64748b",
    lineHeight: "1.55",
    marginBottom: "1.75rem",
    flexGrow: 1,
  },
  actionArea: {
    width: "100%",
    display: "flex",
    flexDirection: "column",
    gap: "0.6rem",
    alignItems: "center",
  },
  btn: {
    width: "100%",
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "0.5rem",
    padding: "0.75rem 1rem",
    borderRadius: "8px",
    color: "#fff",
    textDecoration: "none",
    fontWeight: "600",
    fontSize: "0.92rem",
    boxSizing: "border-box",
  },
  subLink: {
    fontSize: "0.82rem",
    color: "#2563eb",
    textDecoration: "none",
    fontWeight: "500",
    marginTop: "0.2rem",
  },
  note: {
    fontSize: "0.78rem",
    color: "#94a3b8",
    marginTop: "0.2rem",
  },
  techBanner: {
    display: "flex",
    flexWrap: "wrap",
    gap: "0.75rem",
    alignItems: "center",
    justifyContent: "center",
    padding: "0.75rem 1.5rem",
    background: "#fff",
    borderRadius: "30px",
    border: "1px solid #cbd5e1",
    fontSize: "0.82rem",
    color: "#475569",
    boxShadow: "0 2px 6px rgba(0,0,0,0.03)",
  },
};

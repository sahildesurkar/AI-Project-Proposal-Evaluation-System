/**
 * pages/hod/HODLogin.jsx
 * ──────────────────────
 * Dedicated HOD Portal Login.
 * Authenticates strictly via POST /auth/hod/login.
 */

import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "react-hot-toast";
import { ShieldCheck, Eye, EyeOff, ArrowLeft } from "lucide-react";
import api from "../../api/axios";
import { useAuth } from "../../context/AuthContext";

export default function HODLogin() {
  const { login } = useAuth();
  // const [form, setForm] = useState({ email: "hod_cse@college.edu", password: "HodPass@123" });
  const [form, setForm] = useState({ email: "", password: "" });
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (!form.email || !form.password) {
      toast.error("Please enter your HOD credentials.");
      return;
    }
    setLoading(true);
    try {
      const { data } = await api.post("/auth/hod/login", form);
      toast.success(`Welcome, Dr. ${data.name}! (HOD)`);
      login(data);
    } catch (err) {
      toast.error(err.response?.data?.detail || "HOD authentication failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={styles.wrapper}>
      <div style={styles.card}>
        <Link to="/" style={styles.backLink}>
          <ArrowLeft size={16} /> Back to Portal Selection
        </Link>

        {/* Header */}
        <div style={styles.header}>
          <div style={styles.iconCircle}>
            <ShieldCheck size={32} color="#7c3aed" />
          </div>
          <h1 style={styles.title}>HOD Portal Login</h1>
          <p style={styles.subtitle}>Head of Department governance, approvals monitoring & statistics</p>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit}>
          <div className="form-group" style={{ marginBottom: "1rem" }}>
            <label style={styles.label}>HOD Official Email</label>
            <input
              type="email"
              name="email"
              placeholder="hod_cse@college.edu"
              value={form.email}
              onChange={handleChange}
              style={styles.input}
              autoFocus
            />
          </div>

          <div className="form-group" style={{ marginBottom: "1.25rem" }}>
            <label style={styles.label}>Password</label>
            <div style={{ position: "relative" }}>
              <input
                type={showPassword ? "text" : "password"}
                name="password"
                placeholder="••••••••"
                value={form.password}
                onChange={handleChange}
                style={{ ...styles.input, paddingRight: "2.5rem" }}
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                style={styles.eyeBtn}
                tabIndex={-1}
              >
                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>

          <button
            type="submit"
            className="btn btn-primary"
            disabled={loading}
            style={styles.submitBtn}
          >
            {loading ? "Authenticating…" : "Sign In to HOD Portal"}
          </button>
        </form>

        {/* <div style={styles.helperBox}>
          <strong>Default HOD Demo Account:</strong>
          <br />• Email: <code>hod_cse@college.edu</code>
          <br />• Password: <code>HodPass@123</code>
        </div> */}
      </div>
    </div>
  );
}

const styles = {
  wrapper: {
    minHeight: "100vh",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    padding: "1.5rem",
    background: "linear-gradient(135deg, #f5f3ff 0%, #f8fafc 100%)",
  },
  card: {
    background: "#fff",
    borderRadius: "16px",
    padding: "2.5rem",
    width: "100%",
    maxWidth: "440px",
    boxShadow: "0 10px 25px -5px rgba(0,0,0,0.06), 0 8px 10px -6px rgba(0,0,0,0.04)",
    border: "1px solid #e2e8f0",
  },
  backLink: {
    display: "inline-flex",
    alignItems: "center",
    gap: "0.4rem",
    fontSize: "0.82rem",
    color: "#64748b",
    textDecoration: "none",
    marginBottom: "1.2rem",
  },
  header: {
    textAlign: "center",
    marginBottom: "2rem",
  },
  iconCircle: {
    width: "56px",
    height: "56px",
    borderRadius: "50%",
    background: "#ede9fe",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    margin: "0 auto 1rem auto",
  },
  title: {
    fontSize: "1.45rem",
    fontWeight: "700",
    color: "#0f172a",
    margin: "0 0 0.35rem 0",
  },
  subtitle: {
    fontSize: "0.85rem",
    color: "#64748b",
    margin: 0,
    lineHeight: "1.4",
  },
  label: {
    display: "block",
    fontSize: "0.85rem",
    fontWeight: "600",
    color: "#334155",
    marginBottom: "0.4rem",
  },
  input: {
    width: "100%",
    padding: "0.75rem 0.9rem",
    borderRadius: "8px",
    border: "1px solid #cbd5e1",
    fontSize: "0.92rem",
    outline: "none",
    boxSizing: "border-box",
  },
  eyeBtn: {
    position: "absolute",
    right: "0.75rem",
    top: "50%",
    transform: "translateY(-50%)",
    background: "none",
    border: "none",
    cursor: "pointer",
    color: "#64748b",
  },
  submitBtn: {
    width: "100%",
    padding: "0.8rem",
    borderRadius: "8px",
    background: "#7c3aed",
    color: "#fff",
    border: "none",
    fontWeight: "600",
    fontSize: "0.95rem",
    cursor: "pointer",
  },
  helperBox: {
    marginTop: "1.75rem",
    padding: "0.85rem 1rem",
    background: "#f8fafc",
    borderRadius: "8px",
    fontSize: "0.8rem",
    color: "#475569",
    border: "1px solid #e2e8f0",
    lineHeight: "1.6",
  },
};

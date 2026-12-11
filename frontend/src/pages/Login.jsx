/**
 * pages/Login.jsx
 * ────────────────
 * Login page — works for both students and faculty.
 * Sends POST /auth/login → receives JWT → stores it → redirects.
 */

import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "react-hot-toast";
import { Brain, Eye, EyeOff } from "lucide-react";
import api from "../api/axios";
import { useAuth } from "../context/AuthContext";

export default function Login() {
  const { login } = useAuth();
  const [form, setForm] = useState({ email: "", password: "" });
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (!form.email || !form.password) {
      toast.error("Please enter your email and password.");
      return;
    }
    setLoading(true);
    try {
      const { data } = await api.post("/auth/login", form);
      toast.success(`Welcome back, ${data.name}!`);
      login(data);                // stores token + redirects
    } catch (err) {
      toast.error(err.response?.data?.detail || "Login failed. Check your credentials.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={styles.wrapper}>
      <div style={styles.card}>
        {/* Header */}
        <div style={styles.header}>
          <Brain size={36} color="var(--primary)" />
          <h1 style={styles.title}>SimilarityCheck</h1>
          <p style={styles.subtitle}>AI-Powered Project Proposal Evaluator</p>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label>Email Address</label>
            <input 
              type="email"
              name="email"
              placeholder="college email or Student@gmail.com"
              value={form.email}
              onChange={handleChange}
              autoFocus
            />
          </div>

          <div className="form-group">
            <label>Password</label>
            <div style={{ position: "relative" }}>
              <input
                type={showPassword ? "text" : "password"}
                name="password"
                placeholder="••••••••"
                value={form.password}
                onChange={handleChange}
                style={{ paddingRight: "2.5rem" }}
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
            style={{ width: "100%", justifyContent: "center", padding: "0.75rem" }}
          >
            {loading ? "Signing in…" : "Sign In"}
          </button>
        </form>

        {/* Register link */}
        <p style={styles.footer}>
          Don't have an account?{" "}
          <Link to="/register" style={{ color: "var(--primary)", fontWeight: 600 }}>
            Register here
          </Link>
        </p>

        {/* Demo credentials hint
        <div style={styles.demoHint}>
          <strong>Demo Admin:</strong> admin@similarity.app / Admin@1234
        </div> */}
      </div>
    </div>
  );
}

const styles = {
  wrapper: {
    minHeight: "100vh",
    background: "linear-gradient(135deg, #e0e7ff 0%, #f8fafc 100%)",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    padding: "1rem",
  },
  card: {
    background: "#fff",
    borderRadius: "16px",
    boxShadow: "var(--shadow-lg)",
    padding: "2.5rem",
    width: "100%",
    maxWidth: "420px",
  },
  header: {
    textAlign: "center",
    marginBottom: "2rem",
  },
  title: {
    fontSize: "1.6rem",
    fontWeight: 700,
    marginTop: "0.5rem",
  },
  subtitle: {
    color: "var(--text-muted)",
    fontSize: "0.85rem",
    marginTop: "0.25rem",
  },
  eyeBtn: {
    position: "absolute",
    right: "0.75rem",
    top: "50%",
    transform: "translateY(-50%)",
    background: "none",
    border: "none",
    cursor: "pointer",
    color: "var(--text-muted)",
    display: "flex",
    alignItems: "center",
  },
  footer: {
    textAlign: "center",
    marginTop: "1.25rem",
    fontSize: "0.88rem",
    color: "var(--text-muted)",
  },
  demoHint: {
    marginTop: "1rem",
    background: "var(--primary-light)",
    borderRadius: "8px",
    padding: "0.6rem 0.9rem",
    fontSize: "0.78rem",
    color: "var(--primary-dark)",
    textAlign: "center",
  },
};

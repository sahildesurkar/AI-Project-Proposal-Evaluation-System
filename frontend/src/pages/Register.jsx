/**
 * pages/Register.jsx
 * ───────────────────
 * Student registration with dynamic Department & Section selection
 * and Email OTP verification.
 */

import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "react-hot-toast";
import { Brain, CheckCircle, Mail, Send, ShieldCheck } from "lucide-react";
import api from "../api/axios";

export default function Register() {
  const navigate = useNavigate();

  // Public departments and sections
  const [departments, setDepartments] = useState([]);
  const [availableSections, setAvailableSections] = useState([]);

  // Form state
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    confirmPassword: "",
    student_usn: "",
    department_id: "",
    section_id: "",
    academic_year: "2026-2027",
    semester: "5",
  });

  // OTP state
  const [otp, setOtp] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [otpVerified, setOtpVerified] = useState(false);
  const [otpLoading, setOtpLoading] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  const [submitting, setSubmitting] = useState(false);

  // Fetch departments on mount
  useEffect(() => {
    async function loadDepts() {
      try {
        const { data } = await api.get("/auth/public-departments");
        setDepartments(data);
        if (data.length > 0) {
          // Default to first department
          const first = data[0];
          setForm((prev) => ({
            ...prev,
            department_id: first.id,
            section_id: first.sections.length > 0 ? first.sections[0].id : "",
          }));
          setAvailableSections(first.sections);
        }
      } catch (err) {
        console.error("Failed to load departments", err);
      }
    }
    loadDepts();
  }, []);

  // Cooldown timer effect
  useEffect(() => {
    if (cooldown > 0) {
      const timer = setTimeout(() => setCooldown(cooldown - 1), 1000);
      return () => clearTimeout(timer);
    }
  }, [cooldown]);

  // Handle department change -> update sections dropdown dynamically
  function handleDepartmentChange(e) {
    const deptId = parseInt(e.target.value);
    const selectedDept = departments.find((d) => d.id === deptId);
    const secs = selectedDept ? selectedDept.sections : [];
    setAvailableSections(secs);
    setForm({
      ...form,
      department_id: deptId,
      section_id: secs.length > 0 ? secs[0].id : "",
    });
  }

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
  }

  // Send Email OTP
  async function handleSendOTP() {
    if (!form.email || !form.email.includes("@")) {
      toast.error("Please enter a valid email address first.");
      return;
    }
    setOtpLoading(true);
    try {
      const { data } = await api.post("/auth/send-otp", {
        email: form.email,
        purpose: "register",
      });
      toast.success(data.message || "Verification code sent to your email!");
      setOtpSent(true);
      setCooldown(60);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to send verification code.");
    } finally {
      setOtpLoading(false);
    }
  }

  // Verify Email OTP
  async function handleVerifyOTP() {
    if (!otp || otp.length < 6) {
      toast.error("Please enter the 6-digit OTP code.");
      return;
    }
    setOtpLoading(true);
    try {
      await api.post("/auth/verify-otp", {
        email: form.email,
        otp: otp.trim(),
        purpose: "register",
      });
      toast.success("Email verified successfully!");
      setOtpVerified(true);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Invalid or expired OTP.");
    } finally {
      setOtpLoading(false);
    }
  }

  // Submit Registration
  async function handleSubmit(e) {
    e.preventDefault();

    if (!form.name || !form.email || !form.password || !form.student_usn) {
      toast.error("Please fill in all required fields.");
      return;
    }
    if (form.password !== form.confirmPassword) {
      toast.error("Passwords do not match.");
      return;
    }
    if (form.password.length < 6) {
      toast.error("Password must be at least 6 characters.");
      return;
    }
    if (!form.department_id || !form.section_id) {
      toast.error("Please select your Department and Section.");
      return;
    }
    if (!otpVerified) {
      toast.error("Please verify your email address using the OTP code before registering.");
      return;
    }

    setSubmitting(true);
    try {
      await api.post("/auth/register-student", {
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
        student_usn: form.student_usn.trim().toUpperCase(),
        department_id: parseInt(form.department_id),
        section_id: parseInt(form.section_id),
        academic_year: form.academic_year,
        semester: form.semester,
        otp: otp.trim(),
      });
      toast.success("Registration complete! You may now sign in.");
      navigate("/login");
    } catch (err) {
      toast.error(err.response?.data?.detail || "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div style={styles.wrapper}>
      <div style={styles.card}>
        <div style={styles.header}>
          <Brain size={36} color="var(--primary)" />
          <h1 style={styles.title}>Student Registration</h1>
          <p style={styles.subtitle}>Join your Department & Section on SimilarityCheck</p>
        </div>

        <form onSubmit={handleSubmit}>
          {/* Full Name & USN */}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" }}>
            <div className="form-group">
              <label>Full Name *</label>
              <input
                type="text"
                name="name"
                placeholder="e.g. Sahil Laxman Desurkar"
                value={form.name}
                onChange={handleChange}
                required
              />
            </div>
            <div className="form-group">
              <label>Student USN *</label>
              <input
                type="text"
                name="student_usn"
                placeholder="1NH25CS431"
                value={form.student_usn}
                onChange={handleChange}
                required
              />
            </div>
          </div>

          {/* Department & Section (Dynamic dropdowns) */}
          <div style={{ display: "grid", gridTemplateColumns: "1.3fr 1fr", gap: "0.75rem" }}>
            <div className="form-group">
              <label>Department *</label>
              <select
                name="department_id"
                value={form.department_id}
                onChange={handleDepartmentChange}
                required
              >
                {departments.map((dept) => (
                  <option key={dept.id} value={dept.id}>
                    {dept.department_code} - {dept.department_name}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label>Section *</label>
              <select
                name="section_id"
                value={form.section_id}
                onChange={handleChange}
                required
              >
                {availableSections.map((sec) => (
                  <option key={sec.id} value={sec.id}>
                    {sec.section_name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Academic Year & Semester */}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" }}>
            <div className="form-group">
              <label>Academic Year</label>
              <input
                type="text"
                name="academic_year"
                value={form.academic_year}
                onChange={handleChange}
                placeholder="2026-2027"
              />
            </div>
            <div className="form-group">
              <label>Semester</label>
              <input
                type="text"
                name="semester"
                value={form.semester}
                onChange={handleChange}
                placeholder="5"
              />
            </div>
          </div>

          {/* Email with OTP Verification */}
          <div className="form-group">
            <label style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Email Address *</span>
              {otpVerified && (
                <span className="badge badge-green" style={{ fontSize: "0.75rem" }}>
                  <CheckCircle size={12} /> Verified
                </span>
              )}
            </label>
            <div style={{ display: "flex", gap: "0.5rem" }}>
              <input
                type="email"
                name="email"
                placeholder="college email or Student@gmail.com"
                value={form.email}
                onChange={handleChange}
                disabled={otpVerified}
                required
              />
              {!otpVerified && (
                <button
                  type="button"
                  className="btn btn-outline"
                  onClick={handleSendOTP}
                  disabled={otpLoading || cooldown > 0}
                  style={{ whiteSpace: "nowrap", padding: "0.5rem 0.9rem", fontSize: "0.82rem" }}
                >
                  {cooldown > 0 ? `Resend (${cooldown}s)` : otpSent ? "Resend" : "Send OTP"}
                </button>
              )}
            </div>
          </div>

          {/* OTP Code Input Box */}
          {otpSent && !otpVerified && (
            <div style={{
              background: "#f0fdf4",
              border: "1px solid #bbf7d0",
              borderRadius: "8px",
              padding: "0.75rem",
              marginBottom: "1rem",
            }}>
              <label style={{ fontSize: "0.82rem", fontWeight: 600, color: "#15803d", marginBottom: "0.3rem", display: "block" }}>
                Enter 6-Digit OTP sent to your email:
              </label>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <input
                  type="text"
                  maxLength={6}
                  placeholder="123456"
                  value={otp}
                  onChange={(e) => setOtp(e.target.value)}
                  style={{ letterSpacing: "4px", fontWeight: 700, fontSize: "1.1rem", textAlign: "center" }}
                />
                <button
                  type="button"
                  className="btn btn-success"
                  onClick={handleVerifyOTP}
                  disabled={otpLoading}
                  style={{ whiteSpace: "nowrap" }}
                >
                  <ShieldCheck size={16} /> Verify
                </button>
              </div>
              <small style={{ color: "#166534", fontSize: "0.75rem", display: "block", marginTop: "0.4rem" }}>
                Valid for 5 minutes. Check console if running in development mode.
              </small>
            </div>
          )}

          {/* Password & Confirm */}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" }}>
            <div className="form-group">
              <label>Password *</label>
              <input
                type="password"
                name="password"
                placeholder="Min 6 characters"
                value={form.password}
                onChange={handleChange}
                required
              />
            </div>
            <div className="form-group">
              <label>Confirm Password *</label>
              <input
                type="password"
                name="confirmPassword"
                placeholder="Repeat password"
                value={form.confirmPassword}
                onChange={handleChange}
                required
              />
            </div>
          </div>

          <button
            type="submit"
            className="btn btn-primary"
            disabled={submitting || !otpVerified}
            style={{ width: "100%", justifyContent: "center", padding: "0.75rem", marginTop: "0.5rem" }}
          >
            {submitting ? "Registering…" : "Complete Student Registration"}
          </button>
        </form>

        <p style={styles.footer}>
          Already registered?{" "}
          <Link to="/login" style={{ color: "var(--primary)", fontWeight: 600 }}>
            Sign In
          </Link>
        </p>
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
    padding: "2rem 1rem",
  },
  card: {
    background: "#fff",
    borderRadius: "16px",
    boxShadow: "var(--shadow-lg)",
    padding: "2.25rem",
    width: "100%",
    maxWidth: "520px",
  },
  header: { textAlign: "center", marginBottom: "1.5rem" },
  title: { fontSize: "1.6rem", fontWeight: 700, marginTop: "0.5rem" },
  subtitle: { color: "var(--text-muted)", fontSize: "0.85rem" },
  footer: { textAlign: "center", marginTop: "1.25rem", fontSize: "0.88rem", color: "var(--text-muted)" },
};

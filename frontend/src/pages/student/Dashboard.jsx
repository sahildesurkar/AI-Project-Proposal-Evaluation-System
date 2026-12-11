/**
 * pages/student/Dashboard.jsx
 * ────────────────────────────
 * Student home page after login.
 * Displays Department, Section, USN, FIFO queue status,
 * multiple submissions, and approved project status.
 */

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PlusCircle, FileText, Clock, CheckCircle, XCircle, RefreshCw, Building2, AlertCircle } from "lucide-react";
import { toast } from "react-hot-toast";
import Navbar from "../../components/Navbar";
import { useAuth } from "../../context/AuthContext";
import api from "../../api/axios";

const statusConfig = {
  submitted:            { label: "AI Approved ✅ (In Faculty Queue)", cls: "badge-green" },
  ai_approved:          { label: "AI Approved ✅ (In Faculty Queue)", cls: "badge-green" },
  waiting_review:       { label: "AI Approved ✅ (In Faculty Queue)", cls: "badge-green" },
  pending:              { label: "AI Approved ✅ (In Faculty Queue)", cls: "badge-green" },
  forwarded:            { label: "AI Approved ✅ (In Faculty Queue)", cls: "badge-green" },
  under_review:         { label: "Under Faculty Review ⏳",           cls: "badge-purple" },
  approved:             { label: "Approved ✅",                       cls: "badge-green"  },
  rejected_by_ai:       { label: "Rejected by AI 🤖",                 cls: "badge-red"    },
  rejected_by_faculty:  { label: "Rejected by Faculty ❌",            cls: "badge-red"    },
  rejected:             { label: "Rejected by Faculty ❌",            cls: "badge-red"    },
  revision:             { label: "Revision Needed ⚠️",                 cls: "badge-yellow" },
  withdrawn:            { label: "Withdrawn / Closed",                cls: "badge-gray"   },
};

export default function StudentDashboard() {
  const { user } = useAuth();
  const [profile, setProfile] = useState(null);
  const [submissions, setSubmissions] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
  }, []);

  async function fetchData() {
    setLoading(true);
    try {
      const [profRes, subsRes] = await Promise.all([
        api.get("/auth/me"),
        api.get("/submissions/"),
      ]);
      setProfile(profRes.data);
      setSubmissions(subsRes.data);
    } catch {
      toast.error("Failed to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }

  // Check if student already has an approved project
  const approvedSub = submissions.find((s) => s.status === "approved");

  const waitingCount = submissions.filter((s) => ["waiting_review", "submitted", "pending", "forwarded"].includes(s.status)).length;
  const underReviewCount = submissions.filter((s) => s.status === "under_review").length;
  const approvedCount = approvedSub ? 1 : 0;
  const rejectedAiCount = submissions.filter((s) => s.status === "rejected_by_ai").length;
  const rejectedFacultyCount = submissions.filter((s) => ["rejected", "rejected_by_faculty"].includes(s.status)).length;

  return (
    <>
      <Navbar />
      <div className="page-wrapper">
        {/* Student Profile Info Banner */}
        <div className="card" style={{ marginBottom: "1.5rem", background: "linear-gradient(135deg, #ffffff 0%, #f5f3ff 100%)", borderLeft: "4px solid var(--primary)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "1rem" }}>
            <div>
              <h1 className="page-title" style={{ fontSize: "1.5rem" }}>
                Welcome, {profile ? profile.name : user?.name}! 👋
              </h1>
              <p style={{ color: "var(--text-muted)", fontSize: "0.85rem", marginTop: "0.2rem" }}>
                USN: <strong>{profile?.usn || "N/A"}</strong> • Email: {profile?.email}
              </p>
            </div>
            {profile && profile.department_name && (
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                <span className="badge badge-purple" style={{ padding: "0.35rem 0.75rem", fontSize: "0.82rem" }}>
                  <Building2 size={13} style={{ marginRight: "3px" }} />
                  Dept: {profile.department_code} ({profile.department_name})
                </span>
                <span className="badge badge-blue" style={{ padding: "0.35rem 0.75rem", fontSize: "0.82rem" }}>
                  Section: {profile.section_name || "N/A"}
                </span>
                <span className="badge badge-gray" style={{ padding: "0.35rem 0.75rem", fontSize: "0.82rem" }}>
                  Year: {profile.academic_year || "2026-2027"} (Sem {profile.semester || "5"})
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Approved Project Alert (Blocks new submissions) */}
        {approvedSub && (
          <div style={{
            background: "#f0fdf4",
            border: "1px solid #86efac",
            borderRadius: "12px",
            padding: "1rem 1.25rem",
            marginBottom: "1.5rem",
            display: "flex",
            alignItems: "center",
            gap: "0.75rem",
          }}>
            <CheckCircle size={24} color="#16a34a" style={{ flexShrink: 0 }} />
            <div>
              <p style={{ fontWeight: 700, color: "#15803d", fontSize: "0.95rem" }}>
                Your project proposal has been approved! 🎉
              </p>
              <p style={{ color: "#166534", fontSize: "0.85rem", marginTop: "2px" }}>
                <strong>Approved Title:</strong> {approvedSub.title}. You have fulfilled the submission requirement.
              </p>
            </div>
          </div>
        )}

        {/* Stats cards */}
        <div style={styles.statsGrid}>
          <StatCard label="Total Submitted" value={submissions.length} icon={<FileText size={20} />} color="var(--primary)" />
          <StatCard label="Waiting for Review" value={waitingCount} icon={<Clock size={20} />} color="var(--warning)" />
          <StatCard label="Under Review" value={underReviewCount} icon={<AlertCircle size={20} />} color="var(--info)" />
          <StatCard label="Approved" value={approvedCount} icon={<CheckCircle size={20} />} color="var(--success)" />
          <StatCard label="Rejected by AI" value={rejectedAiCount} icon={<XCircle size={20} />} color="#dc2626" />
          <StatCard label="Rejected by Faculty" value={rejectedFacultyCount} icon={<XCircle size={20} />} color="#b91c1c" />
        </div>

        {/* Actions bar */}
        <div style={{ display: "flex", gap: "0.75rem", marginBottom: "1.5rem", flexWrap: "wrap", alignItems: "center" }}>
          {!approvedSub ? (
            <Link to="/student/submit" className="btn btn-primary">
              <PlusCircle size={16} /> Submit New Synopsis PDF
            </Link>
          ) : (
            <span style={{ fontSize: "0.85rem", color: "var(--text-muted)" }}>
              🔒 Submissions locked (Project approved).
            </span>
          )}
          <button className="btn btn-outline" onClick={fetchData}>
            <RefreshCw size={15} /> Refresh
          </button>
        </div>

        {/* Submissions list */}
        <div className="card">
          <h2 style={{ fontWeight: 700, marginBottom: "1rem", fontSize: "1.05rem" }}>
            My Project Proposals
          </h2>

          {loading ? (
            <div style={{ display: "flex", justifyContent: "center", padding: "2.5rem" }}>
              <div className="spinner" />
            </div>
          ) : submissions.length === 0 ? (
            <div style={styles.empty}>
              <FileText size={40} color="var(--text-muted)" />
              <p style={{ color: "var(--text-muted)", marginTop: "0.75rem" }}>
                No project proposals submitted yet.
              </p>
              <Link to="/student/submit" className="btn btn-primary" style={{ marginTop: "0.75rem" }}>
                Submit Your Synopsis
              </Link>
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
              {submissions.map((sub) => {
                const cfg = statusConfig[sub.status] || { label: sub.status, cls: "badge-gray" };
                return (
                  <div
                    key={sub.id}
                    style={styles.submissionRow}
                  >
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                        <Link
                          to={`/student/submission/${sub.id}`}
                          style={{ fontWeight: 600, fontSize: "0.98rem", color: "var(--text)", textDecoration: "none" }}
                        >
                          {sub.title}
                        </Link>
                        {/* Queue position badge for FIFO queue */}
                        {sub.queue_position && (
                          <span className="badge badge-yellow" style={{ fontSize: "0.72rem" }}>
                            FIFO Queue: #{sub.queue_position} in {sub.department_code}
                          </span>
                        )}
                      </div>

                      <div style={{ display: "flex", gap: "0.75rem", marginTop: "0.35rem", fontSize: "0.78rem", color: "var(--text-muted)", flexWrap: "wrap" }}>
                        <span>Submitted: {new Date(sub.submitted_at).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}</span>
                        <span>•</span>
                        <span>{sub.department_code} • {sub.section_name}</span>
                        {sub.top_score_percent && (
                          <>
                            <span>•</span>
                            <span>Similarity: <strong>{sub.top_score_percent}</strong></span>
                          </>
                        )}
                      </div>

                      {/* Withdrawal reason if closed */}
                      {sub.withdrawal_reason && (
                        <p style={{ fontSize: "0.78rem", color: "#991b1b", marginTop: "0.35rem", background: "#fef2f2", padding: "0.3rem 0.5rem", borderRadius: "4px" }}>
                          ℹ️ {sub.withdrawal_reason}
                        </p>
                      )}

                      {/* AI Rejection message if automatically rejected */}
                      {sub.status === "rejected_by_ai" && (
                        <div style={{ marginTop: "0.45rem", background: "#fef2f2", borderLeft: "3px solid #ef4444", padding: "0.45rem 0.65rem", borderRadius: "4px" }}>
                          <p style={{ fontSize: "0.82rem", fontWeight: 700, color: "#991b1b" }}>
                            🤖 Automatically Rejected by AI Engine (Score: {sub.top_score_percent || "≥ 60%"})
                          </p>
                          <p style={{ fontSize: "0.78rem", color: "#b91c1c", marginTop: "2px" }}>
                            {sub.rejection_reason || "Similarity meets or exceeds the allowed 60% threshold. Please review the similarity report and submit a substantially different proposal."}
                          </p>
                        </div>
                      )}

                      {/* Faculty Rejection message */}
                      {sub.status === "rejected_by_faculty" && (
                        <div style={{ marginTop: "0.45rem", background: "#fff1f2", borderLeft: "3px solid #f43f5e", padding: "0.45rem 0.65rem", borderRadius: "4px" }}>
                          <p style={{ fontSize: "0.82rem", fontWeight: 700, color: "#9f1239" }}>
                            ❌ Rejected by Faculty Evaluation
                          </p>
                          <p style={{ fontSize: "0.78rem", color: "#be123c", marginTop: "2px" }}>
                            {sub.rejection_reason || "Proposal rejected by faculty reviewer."}
                          </p>
                        </div>
                      )}
                    </div>

                    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexShrink: 0 }}>
                      <span className={`badge ${cfg.cls}`}>{cfg.label}</span>
                      <Link to={`/student/submission/${sub.id}`} className="btn btn-outline" style={{ padding: "0.35rem 0.7rem", fontSize: "0.8rem" }}>
                        View Report
                      </Link>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </>
  );
}

function StatCard({ label, value, icon, color }) {
  return (
    <div className="card" style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
      <div style={{
        width: 44, height: 44, borderRadius: "10px",
        background: color + "1a", display: "flex",
        alignItems: "center", justifyContent: "center", color,
        flexShrink: 0,
      }}>
        {icon}
      </div>
      <div>
        <p style={{ fontSize: "1.5rem", fontWeight: 700, lineHeight: 1 }}>{value}</p>
        <p style={{ color: "var(--text-muted)", fontSize: "0.8rem", marginTop: "0.15rem" }}>{label}</p>
      </div>
    </div>
  );
}

const styles = {
  statsGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(170px, 1fr))",
    gap: "1rem",
    marginBottom: "1.5rem",
  },
  submissionRow: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: "1rem",
    padding: "0.9rem 1.1rem",
    border: "1px solid var(--border)",
    borderRadius: "10px",
    background: "#fff",
  },
  empty: {
    textAlign: "center",
    padding: "2.5rem",
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
  },
};

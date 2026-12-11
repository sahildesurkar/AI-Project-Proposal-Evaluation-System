/**
 * pages/faculty/FacultyDashboard.jsx
 * ────────────────────────────────────
 * Department-aware Faculty Dashboard with FIFO Queue processing:
 * - Shows Department & Assigned Sections with Permission Level badge.
 * - Section & Status filters.
 * - Strict FIFO queue ordering (submitted_at ASC, id ASC).
 * - Displays Queue position, Similarity %, and Review Lock state.
 */

import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "react-hot-toast";
import {
  RefreshCw,
  Inbox,
  Clock,
  CheckCircle,
  XCircle,
  Building2,
  Lock,
  ArrowRight,
  Filter,
} from "lucide-react";
import Navbar from "../../components/Navbar";
import api from "../../api/axios";

const statusConfig = {
  submitted:            { label: "AI Approved ✅",         cls: "badge-green" },
  ai_approved:          { label: "AI Approved ✅",         cls: "badge-green" },
  waiting_review:       { label: "AI Approved ✅",         cls: "badge-green" },
  under_review:         { label: "Under Review ⏳",        cls: "badge-purple" },
  approved:             { label: "Faculty Approved ✅",     cls: "badge-green"  },
  rejected_by_ai:       { label: "Rejected by AI 🤖",      cls: "badge-red"    },
  rejected_by_faculty:  { label: "Rejected by Faculty ❌", cls: "badge-red"    },
  rejected:             { label: "Rejected by Faculty ❌", cls: "badge-red"    },
  revision:             { label: "Revision Needed ⚠️",      cls: "badge-yellow" },
  withdrawn:            { label: "Closed / Withdrawn",     cls: "badge-gray"   },
};

export default function FacultyDashboard() {
  const navigate = useNavigate();
  const [submissions, setSubmissions] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  // Filters
  const [selectedSection, setSelectedSection] = useState("");
  const [statusFilter, setStatusFilter] = useState("fifo_queue"); // default to FIFO queue

  useEffect(() => {
    fetchStats();
  }, []);

  useEffect(() => {
    fetchSubmissions();
  }, [selectedSection, statusFilter]);

  async function fetchStats() {
    try {
      const { data } = await api.get("/faculty/stats");
      setStats(data);
    } catch {
      toast.error("Failed to load faculty department stats.");
    }
  }

  async function fetchSubmissions() {
    setLoading(true);
    try {
      const params = {};
      if (selectedSection) params.section_id = selectedSection;
      if (statusFilter && statusFilter !== "all") params.status_filter = statusFilter;

      const { data } = await api.get("/faculty/submissions", { params });
      setSubmissions(data);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to load proposals.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <Navbar />
      <div className="page-wrapper">
        {/* Department Info Header */}
        <div className="card" style={{
          marginBottom: "1.5rem",
          background: "linear-gradient(135deg, #ffffff 0%, #ede9fe 100%)",
          borderLeft: "4px solid var(--primary)",
        }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "1rem" }}>
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <Building2 size={20} color="var(--primary)" />
                <h1 className="page-title" style={{ fontSize: "1.4rem", marginBottom: 0 }}>
                  {stats ? stats.department_name : "Department Faculty Dashboard"}
                </h1>
              </div>
              <p style={{ color: "var(--text-muted)", fontSize: "0.85rem", marginTop: "0.25rem" }}>
                First-In, First-Out (FIFO) Department Proposal Approval System
              </p>
            </div>

            {stats && (
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                <span className={stats.permission_level === "department" ? "badge badge-purple" : "badge badge-blue"} style={{ padding: "0.4rem 0.8rem", fontSize: "0.82rem" }}>
                  {stats.permission_level === "department"
                    ? "🏛️ Department-Level Access (All Sections)"
                    : "📍 Section-Level Access (Assigned Only)"}
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Stats Counter Boxes */}
        {stats && (
          <div style={styles.statsGrid}>
            <StatBox label="Total Proposals" value={stats.total_submissions} color="var(--primary)" />
            <StatBox label="AI Approved (FIFO Queue)" value={stats.waiting_review ?? stats.ai_approved ?? 0} color="var(--success)" />
            <StatBox label="Under Review" value={stats.under_review} color="var(--info)" />
            <StatBox label="Approved Projects" value={stats.approved} color="var(--primary)" />
            <StatBox label="Rejected by AI (History)" value={stats.rejected_by_ai ?? 0} color="#dc2626" />
            <StatBox label="Rejected by Faculty" value={stats.rejected_by_faculty ?? stats.rejected ?? 0} color="#b91c1c" />
          </div>
        )}

        {/* Filter Controls */}
        <div className="card" style={{ marginBottom: "1.25rem", padding: "1rem 1.25rem" }}>
          <div style={{ display: "flex", gap: "1rem", alignItems: "center", flexWrap: "wrap" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
              <Filter size={16} color="var(--text-muted)" />
              <span style={{ fontSize: "0.85rem", fontWeight: 600 }}>Filter By:</span>
            </div>

            {/* Section Filter */}
            <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
              <label style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>Section:</label>
              <select
                value={selectedSection}
                onChange={(e) => setSelectedSection(e.target.value)}
                style={{ padding: "0.35rem 0.75rem", borderRadius: "6px", border: "1px solid var(--border)", fontSize: "0.85rem" }}
              >
                <option value="">
                  {stats && stats.permission_level === "department" ? "All Sections" : "All Assigned Sections"}
                </option>
                {stats &&
                  stats.accessible_sections.map((sec) => (
                    <option key={sec.id} value={sec.id}>
                      {sec.section_name}
                    </option>
                  ))}
              </select>
            </div>

            {/* Status Filter */}
            <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
              <label style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>Queue View:</label>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                style={{ padding: "0.35rem 0.75rem", borderRadius: "6px", border: "1px solid var(--border)", fontSize: "0.85rem" }}
              >
                <option value="fifo_queue">⚡ AI-Approved FIFO Queue (Pending Review &lt; 60%)</option>
                <option value="under_review">⏳ Currently Under Review</option>
                <option value="approved">✅ Faculty Approved Projects</option>
                <option value="rejected_by_faculty">❌ Rejected by Faculty (History)</option>
                <option value="rejected_by_ai">🤖 AI-Rejected Proposals (History & Reports &ge; 60%)</option>
                <option value="all">📋 All Department Submissions (Audit)</option>
              </select>
            </div>

            <button
              className="btn btn-outline"
              onClick={() => { fetchStats(); fetchSubmissions(); }}
              style={{ padding: "0.35rem 0.75rem", fontSize: "0.82rem", marginLeft: "auto" }}
            >
              <RefreshCw size={14} /> Refresh Queue
            </button>
          </div>
        </div>

        {/* Proposals List */}
        <div className="card">
          <h2 style={{ fontWeight: 700, marginBottom: "1rem", fontSize: "1rem", display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Inbox size={18} color="var(--primary)" />
            {statusFilter === "fifo_queue" ? "AI-Approved Department FIFO Queue (Pending Review)" : "Project Submissions"}
            <span className="badge badge-gray" style={{ fontSize: "0.75rem" }}>
              {submissions.length} proposal(s)
            </span>
          </h2>

          {loading ? (
            <div style={{ display: "flex", justifyContent: "center", padding: "2.5rem" }}>
              <div className="spinner" />
            </div>
          ) : submissions.length === 0 ? (
            <p style={{ color: "var(--text-muted)", textAlign: "center", padding: "2.5rem" }}>
              No proposals found matching the selected filters.
            </p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
              {submissions.map((sub) => {
                const cfg = statusConfig[sub.status] || { label: sub.status, cls: "badge-gray" };
                const scoreNum = parseFloat(sub.top_score_percent) || 0;
                const scoreColor =
                  scoreNum >= 80 ? "var(--danger)" : scoreNum >= 60 ? "var(--warning)" : "var(--success)";

                return (
                  <div
                    key={sub.id}
                    style={styles.row}
                  >
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                        <Link
                          to={`/faculty/review/${sub.id}`}
                          style={{ fontWeight: 700, fontSize: "0.98rem", color: "var(--text)", textDecoration: "none" }}
                        >
                          {sub.title}
                        </Link>
                        {/* FIFO Queue Position */}
                        {sub.queue_position && (
                          sub.queue_position === 1 ? (
                            <span className="badge badge-green" style={{ fontSize: "0.75rem", fontWeight: 700 }}>
                              Queue #1 (Current / Next to review)
                            </span>
                          ) : (
                            <span className="badge badge-yellow" style={{ fontSize: "0.75rem" }}>
                              Queue #{sub.queue_position} (Waiting)
                            </span>
                          )
                        )}
                        {/* Review Lock Warning */}
                        {sub.review_locked_by_name && (
                          <span className="badge badge-purple" style={{ fontSize: "0.72rem" }}>
                            <Lock size={11} style={{ marginRight: "2px" }} />
                            Being reviewed by {sub.review_locked_by_name}
                          </span>
                        )}
                      </div>

                      <p style={{ color: "var(--text-muted)", fontSize: "0.8rem", marginTop: "0.3rem" }}>
                        Student: <strong>{sub.student_name}</strong> {sub.student_usn ? `(${sub.student_usn})` : ""}
                        {" • "}
                        <strong>{sub.department_code} • {sub.section_name}</strong>
                        {" • "}
                        Submitted: {new Date(sub.submitted_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}
                      </p>
                    </div>

                    <div style={{ display: "flex", alignItems: "center", gap: "0.85rem", flexShrink: 0 }}>
                      {sub.top_score_percent && (
                        <div style={{ textAlign: "right" }}>
                          <span style={{ fontWeight: 800, color: scoreColor, fontSize: "1rem" }}>
                            {sub.top_score_percent}
                          </span>
                          <span style={{ display: "block", fontSize: "0.68rem", color: "var(--text-muted)" }}>
                            Similarity
                          </span>
                        </div>
                      )}
                      <span className={`badge ${cfg.cls}`}>{cfg.label}</span>
                      {sub.status === "rejected_by_ai" ? (
                        <button
                          className="btn btn-outline"
                          onClick={() => navigate(`/faculty/review/${sub.id}`)}
                          style={{ padding: "0.4rem 0.85rem", fontSize: "0.82rem" }}
                        >
                          View Report (Read-Only)
                        </button>
                      ) : sub.queue_position && sub.queue_position > 1 ? (
                        <button
                          className="btn btn-outline"
                          onClick={() => navigate(`/faculty/review/${sub.id}`)}
                          style={{ padding: "0.4rem 0.85rem", fontSize: "0.82rem", opacity: 0.85 }}
                          title="This proposal is waiting in the FIFO queue. Earlier submissions must be reviewed first."
                        >
                          Queue #{sub.queue_position} (Waiting)
                        </button>
                      ) : (
                        <button
                          className="btn btn-primary"
                          onClick={() => navigate(`/faculty/review/${sub.id}`)}
                          style={{ padding: "0.4rem 0.85rem", fontSize: "0.82rem" }}
                        >
                          Review <ArrowRight size={14} />
                        </button>
                      )}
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

function StatBox({ label, value, color }) {
  return (
    <div className="card" style={{ textAlign: "center", padding: "1.25rem 1rem" }}>
      <p style={{ fontSize: "1.85rem", fontWeight: 800, color, lineHeight: 1 }}>{value}</p>
      <p style={{ color: "var(--text-muted)", fontSize: "0.78rem", marginTop: "0.35rem" }}>{label}</p>
    </div>
  );
}

const styles = {
  statsGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))",
    gap: "1rem",
    marginBottom: "1.5rem",
  },
  row: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: "1rem",
    padding: "0.95rem 1.1rem",
    border: "1px solid var(--border)",
    borderRadius: "10px",
    background: "#fff",
  },
};

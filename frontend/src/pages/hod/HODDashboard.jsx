/**
 * pages/hod/HODDashboard.jsx
 * ──────────────────────────
 * Dedicated Head of Department (HOD) Governance Portal:
 *   - Strictly department-isolated: displays only data for the HOD's department.
 *   - Monitor Department Students & their approved projects.
 *   - Monitor Department Faculty & assign section permissions.
 *   - Monitor all Department proposals (Approved, Pending, AI-Rejected).
 *   - Live Department FIFO Queue tracking.
 *   - Faculty Review Activity Audit Trail.
 *   - Real-time Department Statistics.
 */

import { useEffect, useState } from "react";
import { toast } from "react-hot-toast";
import {
  ShieldCheck,
  Users,
  Award,
  Layers,
  Clock,
  CheckCircle,
  XCircle,
  FileText,
  Search,
  Filter,
  RefreshCw,
  Edit2,
  Check,
  Building,
} from "lucide-react";
import Navbar from "../../components/Navbar";
import api from "../../api/axios";
import { useAuth } from "../../context/AuthContext";

export default function HODDashboard() {
  const { user } = useAuth();

  // Active Tab: "students" | "faculty" | "proposals" | "queue" | "reviews"
  const [activeTab, setActiveTab] = useState("proposals");

  // State
  const [stats, setStats] = useState(null);
  const [students, setStudents] = useState([]);
  const [facultyList, setFacultyList] = useState([]);
  const [proposals, setProposals] = useState([]);
  const [queueData, setQueueData] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [loading, setLoading] = useState(true);

  // Filters
  const [statusFilter, setStatusFilter] = useState("");
  const [sectionFilter, setSectionFilter] = useState("");
  const [searchQuery, setSearchQuery] = useState("");

  // Edit Faculty Modal
  const [editingFaculty, setEditingFaculty] = useState(null);
  const [editPermLevel, setEditPermLevel] = useState("department");
  const [editSections, setEditSections] = useState("");

  useEffect(() => {
    loadAllData();
  }, []);

  async function loadAllData() {
    setLoading(true);
    try {
      const [statsRes, studentsRes, facultyRes, proposalsRes, queueRes, reviewsRes] =
        await Promise.all([
          api.get("/hod/stats"),
          api.get("/hod/students"),
          api.get("/hod/faculty"),
          api.get("/hod/projects"),
          api.get("/hod/queues"),
          api.get("/hod/reviews"),
        ]);

      setStats(statsRes.data);
      setStudents(studentsRes.data);
      setFacultyList(facultyRes.data);
      setProposals(proposalsRes.data);
      setQueueData(queueRes.data);
      setReviews(reviewsRes.data);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to load HOD department data.");
    } finally {
      setLoading(false);
    }
  }

  async function handleUpdateFacultySections(e) {
    e.preventDefault();
    if (!editingFaculty) return;
    try {
      await api.post(
        `/hod/faculty/${editingFaculty.faculty_id}/assign?permission_level=${editPermLevel}&assigned_sections=${encodeURIComponent(
          editSections
        )}`
      );
      toast.success("Faculty section permissions updated successfully!");
      setEditingFaculty(null);
      // Reload faculty list
      const res = await api.get("/hod/faculty");
      setFacultyList(res.data);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to update permissions.");
    }
  }

  // Filtered proposals
  const filteredProposals = proposals.filter((p) => {
    if (statusFilter && p.status !== statusFilter) return false;
    if (sectionFilter && p.section_name !== sectionFilter) return false;
    if (searchQuery) {
      const q = searchQuery.toLowerCase();
      const matchTitle = p.title?.toLowerCase().includes(q);
      const matchUSN = p.student_usn?.toLowerCase().includes(q);
      const matchStudent = p.student_name?.toLowerCase().includes(q);
      if (!matchTitle && !matchUSN && !matchStudent) return false;
    }
    return true;
  });

  return (
    <div style={{ minHeight: "100vh", background: "#f8fafc" }}>
      <Navbar />

      <div style={styles.container}>
        {/* HOD Header Banner */}
        <div style={styles.headerCard}>
          <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
            <div style={styles.headerIcon}>
              <ShieldCheck size={36} color="#fff" />
            </div>
            <div>
              <div style={styles.badge}>HOD GOVERNANCE PORTAL</div>
              <h1 style={styles.headerTitle}>
                {user?.department_name || "Computer Science & Engineering"} ({user?.department_code || "CSE"})
              </h1>
              <p style={styles.headerSub}>
                Head of Department: <strong>Dr. {user?.name || "K. S. Ramanujan"}</strong> ({user?.hod_code || "HOD_CSE_01"})
              </p>
            </div>
          </div>
          <button onClick={loadAllData} style={styles.refreshBtn} title="Refresh Live Data">
            <RefreshCw size={16} /> Refresh Metrics
          </button>
        </div>

        {/* Department Metrics Grid */}
        {stats && (
          <div style={styles.statsGrid}>
            <div style={styles.statCard}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={styles.statLabel}>Enrolled Students</span>
                <Users size={20} color="#2563eb" />
              </div>
              <div style={styles.statNumber}>{stats.total_students}</div>
              <div style={styles.statSub}>Across all sections</div>
            </div>

            <div style={styles.statCard}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={styles.statLabel}>Department Faculty</span>
                <Award size={20} color="#059669" />
              </div>
              <div style={styles.statNumber}>{stats.total_faculty}</div>
              <div style={styles.statSub}>Active evaluators</div>
            </div>

            <div style={styles.statCard}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={styles.statLabel}>Approved Projects</span>
                <CheckCircle size={20} color="#16a34a" />
              </div>
              <div style={styles.statNumber}>{stats.approved}</div>
              <div style={styles.statSub}>Benchmark catalog</div>
            </div>

            <div style={styles.statCard}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={styles.statLabel}>FIFO Queue Depth</span>
                <Clock size={20} color="#d97706" />
              </div>
              <div style={styles.statNumber}>{stats.waiting_review + stats.under_review}</div>
              <div style={styles.statSub}>
                {stats.under_review > 0 ? `${stats.under_review} currently locked` : "Awaiting review"}
              </div>
            </div>

            <div style={styles.statCard}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={styles.statLabel}>Rejected by AI</span>
                <XCircle size={20} color="#dc2626" />
              </div>
              <div style={styles.statNumber}>{stats.rejected}</div>
              <div style={styles.statSub}>Similarity ≥ 60%</div>
            </div>
          </div>
        )}

        {/* Tab Navigation */}
        <div style={styles.tabBar}>
          <button
            onClick={() => setActiveTab("proposals")}
            style={activeTab === "proposals" ? styles.tabActive : styles.tabInactive}
          >
            <FileText size={17} /> All Department Proposals ({proposals.length})
          </button>
          <button
            onClick={() => setActiveTab("queue")}
            style={activeTab === "queue" ? styles.tabActive : styles.tabInactive}
          >
            <Clock size={17} /> Live FIFO Queue ({queueData?.queue_depth || 0})
          </button>
          <button
            onClick={() => setActiveTab("students")}
            style={activeTab === "students" ? styles.tabActive : styles.tabInactive}
          >
            <Users size={17} /> Department Students ({students.length})
          </button>
          <button
            onClick={() => setActiveTab("faculty")}
            style={activeTab === "faculty" ? styles.tabActive : styles.tabInactive}
          >
            <Award size={17} /> Faculty & Section Assignments ({facultyList.length})
          </button>
          <button
            onClick={() => setActiveTab("reviews")}
            style={activeTab === "reviews" ? styles.tabActive : styles.tabInactive}
          >
            <CheckCircle size={17} /> Faculty Review Audit Trail ({reviews.length})
          </button>
        </div>

        {/* TAB 1: ALL DEPARTMENT PROPOSALS */}
        {activeTab === "proposals" && (
          <div style={styles.contentCard}>
            <div style={styles.filterRow}>
              <div style={styles.searchBox}>
                <Search size={16} color="#94a3b8" />
                <input
                  type="text"
                  placeholder="Search by title, student name, or USN…"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  style={styles.searchInput}
                />
              </div>

              <div style={{ display: "flex", gap: "0.75rem" }}>
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  style={styles.select}
                >
                  <option value="">All Statuses</option>
                  <option value="approved">Approved Projects</option>
                  <option value="waiting_review">Waiting Review (FIFO)</option>
                  <option value="under_review">Currently Under Review</option>
                  <option value="rejected_by_ai">Rejected by AI (≥60%)</option>
                  <option value="rejected_by_faculty">Rejected by Faculty</option>
                  <option value="revision">Revision Requested</option>
                </select>

                <select
                  value={sectionFilter}
                  onChange={(e) => setSectionFilter(e.target.value)}
                  style={styles.select}
                >
                  <option value="">All Sections</option>
                  <option value="CSE-A">CSE-A</option>
                  <option value="CSE-B">CSE-B</option>
                  <option value="CSE-C">CSE-C</option>
                </select>
              </div>
            </div>

            <div style={styles.tableWrapper}>
              <table style={styles.table}>
                <thead>
                  <tr style={styles.tableHeader}>
                    <th style={styles.th}>ID / Date</th>
                    <th style={styles.th}>Student / Section</th>
                    <th style={styles.th}>Project Title</th>
                    <th style={styles.th}>Similarity Score</th>
                    <th style={styles.th}>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredProposals.length === 0 ? (
                    <tr>
                      <td colSpan={5} style={styles.emptyTd}>
                        No proposals found matching the selected filters.
                      </td>
                    </tr>
                  ) : (
                    filteredProposals.map((p) => (
                      <tr key={`${p.status}-${p.id}`} style={styles.tr}>
                        <td style={styles.td}>
                          <strong>#{p.id}</strong>
                          <div style={{ fontSize: "0.75rem", color: "#64748b" }}>
                            {new Date(p.submitted_at).toLocaleDateString()}
                          </div>
                        </td>
                        <td style={styles.td}>
                          <strong>{p.student_name || "Student"}</strong>
                          <div style={{ fontSize: "0.78rem", color: "#64748b" }}>
                            {p.student_usn} • <span style={styles.sectionBadge}>{p.section_name}</span>
                          </div>
                        </td>
                        <td style={styles.td}>
                          <div style={{ fontWeight: "600", color: "#0f172a" }}>{p.title}</div>
                          <div style={{ fontSize: "0.78rem", color: "#64748b", marginTop: "2px" }}>
                            {p.problem_stmt?.slice(0, 90)}…
                          </div>
                        </td>
                        <td style={styles.td}>
                          <span
                            style={{
                              fontWeight: "700",
                              fontSize: "0.92rem",
                              color:
                                parseFloat(p.top_score_percent) >= 60
                                  ? "#dc2626"
                                  : parseFloat(p.top_score_percent) >= 40
                                  ? "#d97706"
                                  : "#16a34a",
                            }}
                          >
                            {p.top_score_percent || "0.0%"}
                          </span>
                        </td>
                        <td style={styles.td}>
                          <span style={getStatusPillStyle(p.status)}>
                            {formatStatusText(p.status)}
                          </span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB 2: LIVE FIFO QUEUE */}
        {activeTab === "queue" && (
          <div style={styles.contentCard}>
            <div style={{ marginBottom: "1.25rem" }}>
              <h3 style={{ fontSize: "1.1rem", fontWeight: "700", color: "#0f172a", margin: "0 0 0.35rem 0" }}>
                Live Department FIFO Review Queue
              </h3>
              <p style={{ fontSize: "0.85rem", color: "#64748b", margin: 0 }}>
                Proposals ordered strictly by database submission timestamp. Only proposals with similarity &lt; 60% enter this queue.
              </p>
            </div>

            {queueData?.proposals?.length === 0 ? (
              <div style={styles.emptyNotice}>
                <CheckCircle size={36} color="#16a34a" />
                <p style={{ fontWeight: "600", color: "#16a34a", margin: "0.5rem 0 0 0" }}>
                  The approval queue is completely clear!
                </p>
              </div>
            ) : (
              <div style={styles.tableWrapper}>
                <table style={styles.table}>
                  <thead>
                    <tr style={styles.tableHeader}>
                      <th style={styles.th}>Queue Pos</th>
                      <th style={styles.th}>Proposal Title</th>
                      <th style={styles.th}>Student USN</th>
                      <th style={styles.th}>Section</th>
                      <th style={styles.th}>Submitted At</th>
                      <th style={styles.th}>Reviewer Lock State</th>
                    </tr>
                  </thead>
                  <tbody>
                    {queueData?.proposals?.map((item, idx) => (
                      <tr key={item.id} style={styles.tr}>
                        <td style={styles.td}>
                          <span style={styles.queuePosBadge}>#{idx + 1}</span>
                        </td>
                        <td style={styles.td}>
                          <strong>{item.title}</strong>
                        </td>
                        <td style={styles.td}>{item.student_usn}</td>
                        <td style={styles.td}>
                          <span style={styles.sectionBadge}>{item.section_name}</span>
                        </td>
                        <td style={styles.td}>
                          {new Date(item.submitted_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                        </td>
                        <td style={styles.td}>
                          {item.review_locked_by ? (
                            <span style={{ color: "#d97706", fontWeight: "600", fontSize: "0.82rem" }}>
                              🔒 Under Review ({item.review_locked_by_name || "Faculty"})
                            </span>
                          ) : (
                            <span style={{ color: "#16a34a", fontSize: "0.82rem" }}>
                              Available for Review
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* TAB 3: DEPARTMENT STUDENTS */}
        {activeTab === "students" && (
          <div style={styles.contentCard}>
            <h3 style={{ fontSize: "1.1rem", fontWeight: "700", color: "#0f172a", marginBottom: "1rem" }}>
              Enrolled Department Students ({students.length})
            </h3>
            <div style={styles.tableWrapper}>
              <table style={styles.table}>
                <thead>
                  <tr style={styles.tableHeader}>
                    <th style={styles.th}>USN</th>
                    <th style={styles.th}>Student Name</th>
                    <th style={styles.th}>Section</th>
                    <th style={styles.th}>Email Address</th>
                    <th style={styles.th}>Approved Project Status</th>
                  </tr>
                </thead>
                <tbody>
                  {students.map((s) => (
                    <tr key={s.student_id} style={styles.tr}>
                      <td style={styles.td}>
                        <strong>{s.usn}</strong>
                      </td>
                      <td style={styles.td}>{s.name}</td>
                      <td style={styles.td}>
                        <span style={styles.sectionBadge}>{s.section}</span>
                      </td>
                      <td style={styles.td}>{s.email}</td>
                      <td style={styles.td}>
                        {s.has_approved_project ? (
                          <span style={{ color: "#16a34a", fontWeight: "600", fontSize: "0.85rem" }}>
                            ✅ Approved: #{s.approved_project_id} ('{s.approved_project_title}')
                          </span>
                        ) : s.pending_proposals_count > 0 ? (
                          <span style={{ color: "#d97706", fontSize: "0.85rem" }}>
                            ⏳ {s.pending_proposals_count} Proposal(s) Pending Review
                          </span>
                        ) : (
                          <span style={{ color: "#94a3b8", fontSize: "0.85rem" }}>
                            No proposals submitted yet
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB 4: FACULTY & SECTION PERMISSIONS */}
        {activeTab === "faculty" && (
          <div style={styles.contentCard}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.2rem" }}>
              <div>
                <h3 style={{ fontSize: "1.1rem", fontWeight: "700", color: "#0f172a", margin: "0 0 0.35rem 0" }}>
                  Department Faculty ({facultyList.length})
                </h3>
                <p style={{ fontSize: "0.85rem", color: "#64748b", margin: 0 }}>
                  Assign faculty permissions to department-level or specific sections.
                </p>
              </div>
            </div>

            <div style={styles.tableWrapper}>
              <table style={styles.table}>
                <thead>
                  <tr style={styles.tableHeader}>
                    <th style={styles.th}>Faculty Code</th>
                    <th style={styles.th}>Faculty Name</th>
                    <th style={styles.th}>Official Email</th>
                    <th style={styles.th}>Permission Level</th>
                    <th style={styles.th}>Assigned Sections</th>
                    <th style={styles.th}>Reviews Completed</th>
                    <th style={styles.th}>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {facultyList.map((f) => (
                    <tr key={f.faculty_id} style={styles.tr}>
                      <td style={styles.td}>
                        <strong>{f.faculty_code}</strong>
                      </td>
                      <td style={styles.td}>Prof. {f.name}</td>
                      <td style={styles.td}>{f.email}</td>
                      <td style={styles.td}>
                        <span
                          style={{
                            padding: "0.2rem 0.6rem",
                            borderRadius: "12px",
                            fontSize: "0.78rem",
                            fontWeight: "600",
                            background: f.permission_level === "department" ? "#ede9fe" : "#dbeafe",
                            color: f.permission_level === "department" ? "#6d28d9" : "#1e40af",
                          }}
                        >
                          {f.permission_level === "department" ? "All Sections (Dept-wide)" : "Section Assigned"}
                        </span>
                      </td>
                      <td style={styles.td}>
                        {f.permission_level === "department" ? (
                          <em style={{ color: "#64748b" }}>All Department Sections</em>
                        ) : (
                          f.assigned_sections || "None"
                        )}
                      </td>
                      <td style={styles.td}>
                        <strong>{f.total_reviews_completed}</strong> evaluations
                      </td>
                      <td style={styles.td}>
                        <button
                          onClick={() => {
                            setEditingFaculty(f);
                            setEditPermLevel(f.permission_level);
                            setEditSections(f.assigned_sections || "CSE-A");
                          }}
                          style={styles.editBtn}
                        >
                          <Edit2 size={14} /> Assign Sections
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Edit Modal */}
            {editingFaculty && (
              <div style={styles.modalOverlay}>
                <div style={styles.modalCard}>
                  <h4 style={{ margin: "0 0 1rem 0", fontSize: "1.15rem", fontWeight: "700" }}>
                    Configure Permissions for Prof. {editingFaculty.name}
                  </h4>
                  <form onSubmit={handleUpdateFacultySections}>
                    <div className="form-group" style={{ marginBottom: "1rem" }}>
                      <label style={styles.modalLabel}>Permission Level</label>
                      <select
                        value={editPermLevel}
                        onChange={(e) => setEditPermLevel(e.target.value)}
                        style={styles.select}
                      >
                        <option value="department">Department-Wide (Access all sections)</option>
                        <option value="section">Section-Level (Access only assigned sections)</option>
                      </select>
                    </div>

                    {editPermLevel === "section" && (
                      <div className="form-group" style={{ marginBottom: "1rem" }}>
                        <label style={styles.modalLabel}>Assigned Sections (Comma-separated)</label>
                        <input
                          type="text"
                          value={editSections}
                          onChange={(e) => setEditSections(e.target.value)}
                          placeholder="e.g. CSE-A,CSE-B"
                          style={styles.modalInput}
                        />
                        <small style={{ color: "#64748b" }}>Available sections: CSE-A, CSE-B, CSE-C</small>
                      </div>
                    )}

                    <div style={{ display: "flex", gap: "0.5rem", justifyContent: "flex-end", marginTop: "1.5rem" }}>
                      <button
                        type="button"
                        onClick={() => setEditingFaculty(null)}
                        style={styles.cancelBtn}
                      >
                        Cancel
                      </button>
                      <button type="submit" style={styles.saveBtn}>
                        <Check size={16} /> Save Changes
                      </button>
                    </div>
                  </form>
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 5: FACULTY REVIEW AUDIT TRAIL */}
        {activeTab === "reviews" && (
          <div style={styles.contentCard}>
            <h3 style={{ fontSize: "1.1rem", fontWeight: "700", color: "#0f172a", marginBottom: "1rem" }}>
              Faculty Evaluation Audit Log ({reviews.length})
            </h3>
            <div style={styles.tableWrapper}>
              <table style={styles.table}>
                <thead>
                  <tr style={styles.tableHeader}>
                    <th style={styles.th}>Date & Time</th>
                    <th style={styles.th}>Faculty Reviewer</th>
                    <th style={styles.th}>Project Title</th>
                    <th style={styles.th}>Decision</th>
                    <th style={styles.th}>Evaluation Comments</th>
                  </tr>
                </thead>
                <tbody>
                  {reviews.length === 0 ? (
                    <tr>
                      <td colSpan={5} style={styles.emptyTd}>
                        No evaluation records recorded yet.
                      </td>
                    </tr>
                  ) : (
                    reviews.map((r) => (
                      <tr key={r.review_id} style={styles.tr}>
                        <td style={styles.td}>
                          {new Date(r.reviewed_at).toLocaleDateString()} •{" "}
                          {new Date(r.reviewed_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                        </td>
                        <td style={styles.td}>
                          <strong>{r.faculty_name}</strong>
                          <div style={{ fontSize: "0.75rem", color: "#64748b" }}>{r.faculty_code}</div>
                        </td>
                        <td style={styles.td}>
                          <strong>{r.project_title}</strong>
                        </td>
                        <td style={styles.td}>
                          <span style={getStatusPillStyle(r.decision)}>
                            {r.decision.toUpperCase()}
                          </span>
                        </td>
                        <td style={styles.td}>
                          <em style={{ color: "#334155" }}>"{r.comments || "No comments"}"</em>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function getStatusPillStyle(status) {
  const base = {
    padding: "0.25rem 0.65rem",
    borderRadius: "12px",
    fontSize: "0.75rem",
    fontWeight: "700",
    textTransform: "uppercase",
    display: "inline-block",
  };
  switch (status) {
    case "approved":
      return { ...base, background: "#dcfce7", color: "#166534" };
    case "waiting_review":
    case "submitted":
      return { ...base, background: "#fef3c7", color: "#92400e" };
    case "under_review":
      return { ...base, background: "#e0e7ff", color: "#3730a3" };
    case "rejected_by_ai":
      return { ...base, background: "#fee2e2", color: "#991b1b" };
    case "rejected_by_faculty":
    case "rejected":
      return { ...base, background: "#ffe4e6", color: "#be123c" };
    case "revision":
      return { ...base, background: "#f3e8ff", color: "#6b21a8" };
    default:
      return { ...base, background: "#f1f5f9", color: "#475569" };
  }
}

function formatStatusText(status) {
  switch (status) {
    case "approved":
      return "Approved";
    case "waiting_review":
    case "submitted":
      return "In FIFO Queue";
    case "under_review":
      return "Under Review";
    case "rejected_by_ai":
      return "Rejected by AI";
    case "rejected_by_faculty":
      return "Rejected by Faculty";
    case "revision":
      return "Revision";
    default:
      return status;
  }
}

const styles = {
  container: {
    maxWidth: "1200px",
    margin: "0 auto",
    padding: "1.75rem 1.5rem",
  },
  headerCard: {
    background: "linear-gradient(135deg, #4c1d95 0%, #7c3aed 100%)",
    borderRadius: "16px",
    padding: "1.75rem 2rem",
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    color: "#fff",
    boxShadow: "0 10px 25px -5px rgba(124, 58, 237, 0.25)",
    marginBottom: "1.75rem",
  },
  headerIcon: {
    width: "60px",
    height: "60px",
    borderRadius: "14px",
    background: "rgba(255,255,255,0.18)",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
  },
  badge: {
    display: "inline-block",
    fontSize: "0.7rem",
    fontWeight: "700",
    letterSpacing: "0.08em",
    background: "rgba(255,255,255,0.2)",
    padding: "0.2rem 0.5rem",
    borderRadius: "4px",
    marginBottom: "0.3rem",
  },
  headerTitle: {
    fontSize: "1.5rem",
    fontWeight: "800",
    margin: 0,
  },
  headerSub: {
    fontSize: "0.88rem",
    opacity: 0.9,
    margin: "0.3rem 0 0 0",
  },
  refreshBtn: {
    display: "inline-flex",
    alignItems: "center",
    gap: "0.4rem",
    padding: "0.6rem 1rem",
    borderRadius: "8px",
    background: "rgba(255,255,255,0.15)",
    border: "1px solid rgba(255,255,255,0.25)",
    color: "#fff",
    fontSize: "0.85rem",
    fontWeight: "600",
    cursor: "pointer",
  },
  statsGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
    gap: "1rem",
    marginBottom: "1.75rem",
  },
  statCard: {
    background: "#fff",
    borderRadius: "12px",
    padding: "1.25rem",
    border: "1px solid #e2e8f0",
    boxShadow: "0 2px 5px rgba(0,0,0,0.03)",
  },
  statLabel: {
    fontSize: "0.82rem",
    fontWeight: "600",
    color: "#64748b",
  },
  statNumber: {
    fontSize: "1.75rem",
    fontWeight: "800",
    color: "#0f172a",
    margin: "0.4rem 0 0.15rem 0",
  },
  statSub: {
    fontSize: "0.75rem",
    color: "#94a3b8",
  },
  tabBar: {
    display: "flex",
    gap: "0.5rem",
    borderBottom: "2px solid #e2e8f0",
    marginBottom: "1.5rem",
    overflowX: "auto",
  },
  tabActive: {
    display: "inline-flex",
    alignItems: "center",
    gap: "0.5rem",
    padding: "0.75rem 1.25rem",
    border: "none",
    borderBottom: "3px solid #7c3aed",
    background: "transparent",
    color: "#7c3aed",
    fontWeight: "700",
    fontSize: "0.9rem",
    cursor: "pointer",
    whiteSpace: "nowrap",
  },
  tabInactive: {
    display: "inline-flex",
    alignItems: "center",
    gap: "0.5rem",
    padding: "0.75rem 1.25rem",
    border: "none",
    borderBottom: "3px solid transparent",
    background: "transparent",
    color: "#64748b",
    fontWeight: "500",
    fontSize: "0.9rem",
    cursor: "pointer",
    whiteSpace: "nowrap",
  },
  contentCard: {
    background: "#fff",
    borderRadius: "12px",
    padding: "1.5rem",
    border: "1px solid #e2e8f0",
    boxShadow: "0 4px 6px -1px rgba(0,0,0,0.02)",
  },
  filterRow: {
    display: "flex",
    justifyContent: "space-between",
    flexWrap: "wrap",
    gap: "1rem",
    marginBottom: "1.25rem",
  },
  searchBox: {
    display: "flex",
    alignItems: "center",
    gap: "0.5rem",
    background: "#f1f5f9",
    borderRadius: "8px",
    padding: "0.5rem 0.85rem",
    minWidth: "300px",
  },
  searchInput: {
    border: "none",
    background: "transparent",
    outline: "none",
    width: "100%",
    fontSize: "0.88rem",
  },
  select: {
    padding: "0.5rem 0.85rem",
    borderRadius: "8px",
    border: "1px solid #cbd5e1",
    fontSize: "0.85rem",
    background: "#fff",
    outline: "none",
  },
  tableWrapper: {
    overflowX: "auto",
  },
  table: {
    width: "100%",
    borderCollapse: "collapse",
    textAlign: "left",
  },
  tableHeader: {
    background: "#f8fafc",
    borderBottom: "2px solid #e2e8f0",
  },
  th: {
    padding: "0.75rem 1rem",
    fontSize: "0.8rem",
    fontWeight: "700",
    color: "#475569",
    textTransform: "uppercase",
    letterSpacing: "0.04em",
  },
  tr: {
    borderBottom: "1px solid #f1f5f9",
  },
  td: {
    padding: "0.85rem 1rem",
    fontSize: "0.88rem",
    color: "#1e293b",
    verticalAlign: "middle",
  },
  emptyTd: {
    padding: "2rem",
    textAlign: "center",
    color: "#64748b",
  },
  sectionBadge: {
    display: "inline-block",
    padding: "0.15rem 0.45rem",
    borderRadius: "4px",
    background: "#e2e8f0",
    fontSize: "0.75rem",
    fontWeight: "600",
    color: "#334155",
  },
  queuePosBadge: {
    display: "inline-block",
    padding: "0.2rem 0.6rem",
    borderRadius: "8px",
    background: "#fef3c7",
    color: "#92400e",
    fontWeight: "800",
    fontSize: "0.85rem",
  },
  emptyNotice: {
    padding: "3rem",
    textAlign: "center",
  },
  editBtn: {
    display: "inline-flex",
    alignItems: "center",
    gap: "0.3rem",
    padding: "0.35rem 0.7rem",
    borderRadius: "6px",
    background: "#ede9fe",
    color: "#6d28d9",
    border: "none",
    fontSize: "0.8rem",
    fontWeight: "600",
    cursor: "pointer",
  },
  modalOverlay: {
    position: "fixed",
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    background: "rgba(15,23,42,0.5)",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    zIndex: 1000,
  },
  modalCard: {
    background: "#fff",
    borderRadius: "12px",
    padding: "1.75rem",
    width: "100%",
    maxWidth: "460px",
    boxShadow: "0 20px 25px -5px rgba(0,0,0,0.2)",
  },
  modalLabel: {
    display: "block",
    fontSize: "0.85rem",
    fontWeight: "600",
    marginBottom: "0.35rem",
    color: "#334155",
  },
  modalInput: {
    width: "100%",
    padding: "0.6rem 0.75rem",
    borderRadius: "6px",
    border: "1px solid #cbd5e1",
    fontSize: "0.88rem",
    boxSizing: "border-box",
  },
  cancelBtn: {
    padding: "0.55rem 1rem",
    borderRadius: "6px",
    border: "1px solid #cbd5e1",
    background: "#fff",
    color: "#64748b",
    fontSize: "0.85rem",
    fontWeight: "600",
    cursor: "pointer",
  },
  saveBtn: {
    display: "inline-flex",
    alignItems: "center",
    gap: "0.4rem",
    padding: "0.55rem 1.1rem",
    borderRadius: "6px",
    border: "none",
    background: "#7c3aed",
    color: "#fff",
    fontSize: "0.85rem",
    fontWeight: "600",
    cursor: "pointer",
  },
};

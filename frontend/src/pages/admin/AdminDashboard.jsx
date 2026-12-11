/**
 * pages/admin/AdminDashboard.jsx
 * ───────────────────────────────
 * College-Wide Admin Management Console:
 *   - Overview & College Statistics
 *   - Departments CRUD & Toggle Active
 *   - Sections CRUD & Toggle Active
 *   - Students List, Search & Section Transfer
 *   - Faculty List, Department Assignment & Section Permission Control
 *   - Department FIFO Queues Monitor
 */

import { useEffect, useState } from "react";
import { toast } from "react-hot-toast";
import {
  Building2,
  FolderTree,
  Users,
  GraduationCap,
  Layers,
  Clock,
  Plus,
  RefreshCw,
  Search,
  CheckCircle2,
  XCircle,
  Edit,
  ArrowRightLeft,
  ShieldAlert,
  BarChart3,
} from "lucide-react";
import Navbar from "../../components/Navbar";
import api from "../../api/axios";

export default function AdminDashboard() {
  const [activeTab, setActiveTab] = useState("overview");

  // Overview stats
  const [stats, setStats] = useState(null);

  // Departments & Sections
  const [departments, setDepartments] = useState([]);
  const [sections, setSections] = useState([]);
  const [selectedDeptFilter, setSelectedDeptFilter] = useState("");

  // Students & Faculty
  const [students, setStudents] = useState([]);
  const [facultyList, setFacultyList] = useState([]);
  const [studentSearch, setStudentSearch] = useState("");

  // FIFO Queues
  const [queues, setQueues] = useState([]);

  // Modals & Forms
  const [showDeptModal, setShowDeptModal] = useState(false);
  const [deptForm, setDeptForm] = useState({ id: null, department_name: "", department_code: "", description: "" });

  const [showSecModal, setShowSecModal] = useState(false);
  const [secForm, setSecForm] = useState({ id: null, department_id: "", section_name: "", academic_year: "2026-2027", semester: "5" });

  const [transferModal, setTransferModal] = useState({ open: false, student: null, new_section_id: "" });
  const [facultyModal, setFacultyModal] = useState({ open: false, faculty: null, department_id: "", permission_level: "department", section_ids: [] });

  const [loading, setLoading] = useState(false);
  const [accessDenied, setAccessDenied] = useState(false);

  useEffect(() => {
    fetchInitialData();
  }, []);

  async function fetchInitialData() {
    setLoading(true);
    setAccessDenied(false);
    try {
      const [statsRes, deptRes] = await Promise.all([
        api.get("/admin/stats"),
        api.get("/admin/departments"),
      ]);
      setStats(statsRes.data);
      setDepartments(deptRes.data);
      if (deptRes.data.length > 0) {
        setSecForm((prev) => ({ ...prev, department_id: deptRes.data[0].id }));
      }
    } catch (err) {
      if (err.response?.status === 403) {
        setAccessDenied(true);
        toast.error("Access Denied: Admin credentials required.");
      } else {
        toast.error(err.response?.data?.detail || "Failed to load admin overview data.");
      }
    } finally {
      setLoading(false);
    }
  }

  // Fetch tab-specific data on tab switch
  useEffect(() => {
    if (activeTab === "sections") fetchSections();
    else if (activeTab === "students") fetchStudents();
    else if (activeTab === "faculty") fetchFaculty();
    else if (activeTab === "queues") fetchQueues();
    else if (activeTab === "overview") fetchInitialData();
  }, [activeTab]);

  async function fetchSections() {
    try {
      const { data } = await api.get("/admin/sections", {
        params: selectedDeptFilter ? { department_id: selectedDeptFilter } : {},
      });
      setSections(data);
    } catch {
      toast.error("Failed to load sections.");
    }
  }

  async function fetchStudents() {
    try {
      const { data } = await api.get("/admin/students", {
        params: studentSearch ? { search: studentSearch } : {},
      });
      setStudents(data);
    } catch {
      toast.error("Failed to load students.");
    }
  }

  async function fetchFaculty() {
    try {
      const { data } = await api.get("/admin/faculty");
      setFacultyList(data);
    } catch {
      toast.error("Failed to load faculty.");
    }
  }

  async function fetchQueues() {
    try {
      const { data } = await api.get("/admin/queues");
      setQueues(data);
    } catch {
      toast.error("Failed to load approval queues.");
    }
  }

  // ── Department Handlers ─────────────────────────────────────────
  async function handleSaveDepartment(e) {
    e.preventDefault();
    try {
      if (deptForm.id) {
        await api.put(`/admin/departments/${deptForm.id}`, deptForm);
        toast.success("Department updated successfully.");
      } else {
        await api.post("/admin/departments", deptForm);
        toast.success("Department created successfully.");
      }
      setShowDeptModal(false);
      setDeptForm({ id: null, department_name: "", department_code: "", description: "" });
      fetchInitialData();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to save department.");
    }
  }

  async function handleToggleDept(id) {
    try {
      const { data } = await api.post(`/admin/departments/${id}/toggle-active`);
      toast.success(data.message);
      fetchInitialData();
    } catch {
      toast.error("Failed to toggle department status.");
    }
  }

  // ── Section Handlers ────────────────────────────────────────────
  async function handleSaveSection(e) {
    e.preventDefault();
    try {
      if (secForm.id) {
        await api.put(`/admin/sections/${secForm.id}`, secForm);
        toast.success("Section updated successfully.");
      } else {
        await api.post("/admin/sections", secForm);
        toast.success("Section created successfully.");
      }
      setShowSecModal(false);
      setSecForm({ id: null, department_id: departments[0]?.id || "", section_name: "", academic_year: "2026-2027", semester: "5" });
      fetchSections();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to save section.");
    }
  }

  async function handleToggleSection(id) {
    try {
      const { data } = await api.post(`/admin/sections/${id}/toggle-active`);
      toast.success(data.message);
      fetchSections();
    } catch {
      toast.error("Failed to toggle section status.");
    }
  }

  // ── Student Transfer Handler ───────────────────────────────────
  async function handleTransferSubmit(e) {
    e.preventDefault();
    if (!transferModal.new_section_id) {
      toast.error("Please select a target section.");
      return;
    }
    try {
      const { data } = await api.post(`/admin/students/${transferModal.student.user_id}/transfer-section`, {
        new_section_id: parseInt(transferModal.new_section_id),
      });
      toast.success(data.message);
      setTransferModal({ open: false, student: null, new_section_id: "" });
      fetchStudents();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Transfer failed.");
    }
  }

  // ── Faculty Assignment Handler ─────────────────────────────────
  async function handleFacultyAssignSubmit(e) {
    e.preventDefault();
    try {
      const { data } = await api.post(`/admin/faculty/${facultyModal.faculty.user_id}/assign`, {
        department_id: parseInt(facultyModal.department_id),
        permission_level: facultyModal.permission_level,
        section_ids: facultyModal.section_ids.map(Number),
      });
      toast.success(data.message);
      setFacultyModal({ open: false, faculty: null, department_id: "", permission_level: "department", section_ids: [] });
      fetchFaculty();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to assign faculty permissions.");
    }
  }

  async function handleToggleUserActive(userId) {
    try {
      const { data } = await api.post(`/admin/users/${userId}/toggle-active`);
      toast.success(data.message);
      if (activeTab === "students") fetchStudents();
      if (activeTab === "faculty") fetchFaculty();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to update account status.");
    }
  }

  return (
    <>
      <Navbar />
      <div className="page-wrapper" style={{ maxWidth: "1100px" }}>
        {/* Header */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.25rem", flexWrap: "wrap", gap: "1rem" }}>
          <div>
            <h1 className="page-title">College Administration Console</h1>
            <p className="page-subtitle">Manage Departments, Sections, Students, Faculty, and FIFO Queues</p>
          </div>
          <button className="btn btn-outline" onClick={() => fetchInitialData()}>
            <RefreshCw size={15} /> Refresh All
          </button>
        </div>

        {/* Tab Navigation */}
        <div style={styles.tabBar}>
          <TabBtn id="overview" label="Overview & Stats" icon={<BarChart3 size={16} />} active={activeTab} onClick={setActiveTab} />
          <TabBtn id="departments" label="Departments" icon={<Building2 size={16} />} active={activeTab} onClick={setActiveTab} />
          <TabBtn id="sections" label="Sections" icon={<FolderTree size={16} />} active={activeTab} onClick={setActiveTab} />
          <TabBtn id="students" label="Students" icon={<GraduationCap size={16} />} active={activeTab} onClick={setActiveTab} />
          <TabBtn id="faculty" label="Faculty" icon={<Users size={16} />} active={activeTab} onClick={setActiveTab} />
          <TabBtn id="queues" label="FIFO Queues" icon={<Clock size={16} />} active={activeTab} onClick={setActiveTab} />
        </div>

        {/* 403 Forbidden Notice */}
        {accessDenied && (
          <div className="card" style={{ borderLeft: "4px solid #ef4444", background: "#fef2f2", padding: "1.5rem", marginBottom: "1.5rem" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.5rem" }}>
              <ShieldAlert size={24} color="#dc2626" />
              <h2 style={{ fontSize: "1.1rem", fontWeight: 700, color: "#991b1b" }}>
                403 Forbidden: Administrator Access Required
              </h2>
            </div>
            <p style={{ fontSize: "0.9rem", color: "#b91c1c", lineHeight: 1.6 }}>
              You are currently logged in with a non-admin account (Student or Faculty). The College Administration Console and its endpoints (<code>/admin/stats</code>, <code>/admin/departments</code>) are strictly restricted to the <strong>admin</strong> role.
            </p>
            <div style={{ marginTop: "1rem", background: "#fff", padding: "0.75rem 1rem", borderRadius: "8px", border: "1px solid #fecaca", fontSize: "0.85rem", color: "#374151" }}>
              <p><strong>To access the Admin Console:</strong></p>
              <p style={{ marginTop: "0.25rem" }}>1. Click <strong>Logout</strong> in the top-right corner.</p>
              <p>2. Sign in with the System Administrator credentials:</p>
              <p style={{ marginTop: "0.25rem", fontFamily: "monospace" }}>
                Email: <strong>admin@similarity.app</strong> &nbsp;|&nbsp; Password: <strong>Admin@1234</strong>
              </p>
            </div>
          </div>
        )}

        {/* ── TAB 1: OVERVIEW & STATS ────────────────────────────── */}
        {activeTab === "overview" && stats && (
          <div>
            {/* Top Stat Cards */}
            <div style={styles.statsGrid}>
              <StatCard label="Total Departments" value={stats.total_departments} color="var(--primary)" />
              <StatCard label="Total Sections" value={stats.total_sections} color="#8b5cf6" />
              <StatCard label="Registered Students" value={stats.total_students} color="#06b6d4" />
              <StatCard label="Faculty Members" value={stats.total_faculty} color="#ec4899" />
              <StatCard label="Total Proposals" value={stats.total_submissions} color="#3b82f6" />
              <StatCard label="Waiting in Queue" value={stats.waiting_review} color="var(--warning)" />
              <StatCard label="Approved Proposals" value={stats.approved} color="var(--success)" />
              <StatCard label="Rejected" value={stats.rejected} color="var(--danger)" />
            </div>

            {/* Department Breakdown Cards */}
            <h2 style={{ fontSize: "1.1rem", fontWeight: 700, margin: "1.5rem 0 1rem" }}>
              Department-Wise Breakdown
            </h2>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(320px, 1fr))", gap: "1rem" }}>
              {stats.departments.map((d) => (
                <div key={d.department_id} className="card" style={{ borderLeft: "4px solid var(--primary)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.5rem" }}>
                    <h3 style={{ fontSize: "1rem", fontWeight: 700 }}>
                      {d.department_name} ({d.department_code})
                    </h3>
                    <span className="badge badge-purple">{d.total_sections} sections</span>
                  </div>
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem", fontSize: "0.82rem", color: "var(--text-muted)", marginTop: "0.75rem" }}>
                    <p>Students: <strong>{d.total_students}</strong></p>
                    <p>Faculty: <strong>{d.total_faculty}</strong></p>
                    <p>Proposals: <strong>{d.total_submissions}</strong></p>
                    <p>Waiting Queue: <strong>{d.waiting_review}</strong></p>
                    <p>Approved: <strong style={{ color: "var(--success)" }}>{d.approved}</strong></p>
                    <p>Under Review: <strong>{d.under_review}</strong></p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ── TAB 2: DEPARTMENTS MANAGEMENT ──────────────────────── */}
        {activeTab === "departments" && (
          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
              <h2 style={{ fontSize: "1.05rem", fontWeight: 700 }}>College Departments</h2>
              <button
                className="btn btn-primary"
                onClick={() => {
                  setDeptForm({ id: null, department_name: "", department_code: "", description: "" });
                  setShowDeptModal(true);
                }}
              >
                <Plus size={16} /> Add Department
              </button>
            </div>

            <div style={{ overflowX: "auto" }}>
              <table style={styles.table}>
                <thead>
                  <tr>
                    <th>Code</th>
                    <th>Department Name</th>
                    <th>Sections</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {departments.map((dept) => (
                    <tr key={dept.id}>
                      <td><strong>{dept.department_code}</strong></td>
                      <td>{dept.department_name}</td>
                      <td>{dept.sections.map((s) => s.section_name).join(", ") || "None"}</td>
                      <td>
                        <span className={`badge ${dept.is_active ? "badge-green" : "badge-red"}`}>
                          {dept.is_active ? "Active" : "Inactive"}
                        </span>
                      </td>
                      <td>
                        <button
                          className="btn btn-outline"
                          style={{ padding: "0.25rem 0.5rem", fontSize: "0.78rem", marginRight: "0.4rem" }}
                          onClick={() => {
                            setDeptForm({
                              id: dept.id,
                              department_name: dept.department_name,
                              department_code: dept.department_code,
                              description: dept.description || "",
                            });
                            setShowDeptModal(true);
                          }}
                        >
                          <Edit size={12} /> Edit
                        </button>
                        <button
                          className={`btn ${dept.is_active ? "btn-danger" : "btn-success"}`}
                          style={{ padding: "0.25rem 0.5rem", fontSize: "0.78rem" }}
                          onClick={() => handleToggleDept(dept.id)}
                        >
                          {dept.is_active ? "Deactivate" : "Activate"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* ── TAB 3: SECTIONS MANAGEMENT ─────────────────────────── */}
        {activeTab === "sections" && (
          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap", gap: "0.75rem" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                <h2 style={{ fontSize: "1.05rem", fontWeight: 700 }}>Department Sections</h2>
                <select
                  value={selectedDeptFilter}
                  onChange={(e) => {
                    setSelectedDeptFilter(e.target.value);
                  }}
                  style={{ padding: "0.35rem 0.75rem", borderRadius: "6px", border: "1px solid var(--border)", fontSize: "0.85rem" }}
                >
                  <option value="">All Departments</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>{d.department_code} - {d.department_name}</option>
                  ))}
                </select>
                <button className="btn btn-outline" onClick={fetchSections} style={{ padding: "0.35rem 0.6rem" }}>
                  <RefreshCw size={13} />
                </button>
              </div>

              <button
                className="btn btn-primary"
                onClick={() => {
                  setSecForm({
                    id: null,
                    department_id: selectedDeptFilter || departments[0]?.id || "",
                    section_name: "",
                    academic_year: "2026-2027",
                    semester: "5",
                  });
                  setShowSecModal(true);
                }}
              >
                <Plus size={16} /> Add Section
              </button>
            </div>

            <div style={{ overflowX: "auto" }}>
              <table style={styles.table}>
                <thead>
                  <tr>
                    <th>Section Name</th>
                    <th>Department</th>
                    <th>Academic Year</th>
                    <th>Semester</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {sections.map((sec) => {
                    const dept = departments.find((d) => d.id === sec.department_id);
                    return (
                      <tr key={sec.id}>
                        <td><strong>{sec.section_name}</strong></td>
                        <td>{dept ? dept.department_code : sec.department_id}</td>
                        <td>{sec.academic_year}</td>
                        <td>Sem {sec.semester}</td>
                        <td>
                          <span className={`badge ${sec.is_active ? "badge-green" : "badge-red"}`}>
                            {sec.is_active ? "Active" : "Inactive"}
                          </span>
                        </td>
                        <td>
                          <button
                            className="btn btn-outline"
                            style={{ padding: "0.25rem 0.5rem", fontSize: "0.78rem", marginRight: "0.4rem" }}
                            onClick={() => {
                              setSecForm({
                                id: sec.id,
                                department_id: sec.department_id,
                                section_name: sec.section_name,
                                academic_year: sec.academic_year,
                                semester: sec.semester,
                              });
                              setShowSecModal(true);
                            }}
                          >
                            <Edit size={12} /> Edit
                          </button>
                          <button
                            className={`btn ${sec.is_active ? "btn-danger" : "btn-success"}`}
                            style={{ padding: "0.25rem 0.5rem", fontSize: "0.78rem" }}
                            onClick={() => handleToggleSection(sec.id)}
                          >
                            {sec.is_active ? "Deactivate" : "Activate"}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* ── TAB 4: STUDENTS MANAGEMENT ─────────────────────────── */}
        {activeTab === "students" && (
          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap", gap: "0.75rem" }}>
              <h2 style={{ fontSize: "1.05rem", fontWeight: 700 }}>Student Directory & Section Transfer</h2>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <input
                  type="text"
                  placeholder="Search USN, Name, Email..."
                  value={studentSearch}
                  onChange={(e) => setStudentSearch(e.target.value)}
                  style={{ padding: "0.4rem 0.8rem", borderRadius: "6px", border: "1px solid var(--border)", fontSize: "0.85rem", width: "240px" }}
                />
                <button className="btn btn-outline" onClick={fetchStudents}>
                  <Search size={15} />
                </button>
              </div>
            </div>

            <div style={{ overflowX: "auto" }}>
              <table style={styles.table}>
                <thead>
                  <tr>
                    <th>USN</th>
                    <th>Student Name</th>
                    <th>Department</th>
                    <th>Section</th>
                    <th>Proposals</th>
                    <th>Approved?</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {students.map((st) => (
                    <tr key={st.user_id}>
                      <td><strong>{st.usn}</strong></td>
                      <td>
                        {st.name}
                        <span style={{ display: "block", fontSize: "0.72rem", color: "var(--text-muted)" }}>{st.email}</span>
                      </td>
                      <td><span className="badge badge-purple">{st.department_code}</span></td>
                      <td><strong>{st.section_name}</strong></td>
                      <td>{st.total_submissions}</td>
                      <td>
                        {st.has_approved_project ? (
                          <span className="badge badge-green">Approved ✓</span>
                        ) : (
                          <span className="badge badge-yellow">Pending</span>
                        )}
                      </td>
                      <td>
                        <button
                          className="btn btn-outline"
                          style={{ padding: "0.25rem 0.5rem", fontSize: "0.78rem", marginRight: "0.4rem" }}
                          onClick={() => {
                            setTransferModal({ open: true, student: st, new_section_id: "" });
                          }}
                          title="Transfer Section"
                        >
                          <ArrowRightLeft size={12} /> Transfer
                        </button>
                        <button
                          className={`btn ${st.is_active ? "btn-danger" : "btn-success"}`}
                          style={{ padding: "0.25rem 0.5rem", fontSize: "0.78rem" }}
                          onClick={() => handleToggleUserActive(st.user_id)}
                        >
                          {st.is_active ? "Deactivate" : "Activate"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* ── TAB 5: FACULTY MANAGEMENT ──────────────────────────── */}
        {activeTab === "faculty" && (
          <div className="card">
            <h2 style={{ fontSize: "1.05rem", fontWeight: 700, marginBottom: "1rem" }}>
              Faculty Directory & Permission Level Assignment
            </h2>
            <div style={{ overflowX: "auto" }}>
              <table style={styles.table}>
                <thead>
                  <tr>
                    <th>Faculty ID</th>
                    <th>Name & Email</th>
                    <th>Department</th>
                    <th>Permission Level</th>
                    <th>Assigned Sections</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {facultyList.map((f) => (
                    <tr key={f.user_id}>
                      <td><strong>{f.faculty_id}</strong></td>
                      <td>
                        {f.name}
                        <span style={{ display: "block", fontSize: "0.72rem", color: "var(--text-muted)" }}>{f.email}</span>
                      </td>
                      <td><span className="badge badge-purple">{f.department_code}</span></td>
                      <td>
                        <span className={f.permission_level === "department" ? "badge badge-purple" : "badge badge-blue"}>
                          {f.permission_level === "department" ? "Department-Level" : "Section-Level"}
                        </span>
                      </td>
                      <td>
                        {f.permission_level === "department"
                          ? "All Sections in " + f.department_code
                          : f.assigned_sections.map((s) => s.section_name).join(", ") || "None Assigned"}
                      </td>
                      <td>
                        <button
                          className="btn btn-primary"
                          style={{ padding: "0.25rem 0.6rem", fontSize: "0.78rem", marginRight: "0.4rem" }}
                          onClick={() => {
                            setFacultyModal({
                              open: true,
                              faculty: f,
                              department_id: f.department_id,
                              permission_level: f.permission_level,
                              section_ids: f.assigned_sections.map((s) => s.id),
                            });
                          }}
                        >
                          <Edit size={12} /> Assign
                        </button>
                        <button
                          className={`btn ${f.is_active ? "btn-danger" : "btn-success"}`}
                          style={{ padding: "0.25rem 0.5rem", fontSize: "0.78rem" }}
                          onClick={() => handleToggleUserActive(f.user_id)}
                        >
                          {f.is_active ? "Deactivate" : "Activate"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* ── TAB 6: FIFO QUEUES MONITOR ─────────────────────────── */}
        {activeTab === "queues" && (
          <div>
            <h2 style={{ fontSize: "1.1rem", fontWeight: 700, marginBottom: "1rem" }}>
              Real-Time Department FIFO Queues
            </h2>
            <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
              {queues.map((q) => (
                <div key={q.department_id} className="card">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem", borderBottom: "1px solid var(--border)", paddingBottom: "0.5rem" }}>
                    <div>
                      <h3 style={{ fontSize: "1.05rem", fontWeight: 700 }}>
                        {q.department_name} ({q.department_code})
                      </h3>
                      <p style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                        Current Queue Depth: <strong>{q.queue_depth} proposal(s)</strong> waiting for review
                      </p>
                    </div>
                    <span className="badge badge-purple" style={{ fontSize: "0.82rem" }}>
                      FIFO Queue Mode
                    </span>
                  </div>

                  {q.proposals.length === 0 ? (
                    <p style={{ color: "var(--text-muted)", fontSize: "0.85rem", padding: "1rem 0" }}>
                      Queue is currently empty for this department.
                    </p>
                  ) : (
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
                      {q.proposals.map((p, idx) => (
                        <div key={p.id} style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          padding: "0.65rem 0.9rem",
                          border: "1px solid var(--border)",
                          borderRadius: "8px",
                          background: "var(--bg)",
                        }}>
                          <div>
                            <span style={{ fontWeight: 700, color: "var(--primary)", marginRight: "0.5rem" }}>
                              #{idx + 1}
                            </span>
                            <strong>{p.title}</strong>
                            <span style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginLeft: "0.5rem" }}>
                              ({p.student_name} • {p.section_name})
                            </span>
                          </div>
                          <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                            {new Date(p.submitted_at).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ── MODAL: Department Create / Edit ────────────────────── */}
        {showDeptModal && (
          <div style={styles.modalOverlay}>
            <div style={styles.modalContent}>
              <h3 style={{ marginBottom: "1rem" }}>{deptForm.id ? "Edit Department" : "Add Department"}</h3>
              <form onSubmit={handleSaveDepartment}>
                <div className="form-group">
                  <label>Department Name *</label>
                  <input
                    type="text"
                    value={deptForm.department_name}
                    onChange={(e) => setDeptForm({ ...deptForm, department_name: e.target.value })}
                    placeholder="e.g. Computer Science & Engineering"
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Department Code *</label>
                  <input
                    type="text"
                    value={deptForm.department_code}
                    onChange={(e) => setDeptForm({ ...deptForm, department_code: e.target.value })}
                    placeholder="e.g. CSE"
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Description</label>
                  <textarea
                    value={deptForm.description}
                    onChange={(e) => setDeptForm({ ...deptForm, description: e.target.value })}
                    rows={2}
                  />
                </div>
                <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem" }}>
                  <button type="button" className="btn btn-outline" onClick={() => setShowDeptModal(false)}>Cancel</button>
                  <button type="submit" className="btn btn-primary">Save Department</button>
                </div>
              </form>
            </div>
          </div>
        )}

        {/* ── MODAL: Section Create / Edit ──────────────────────── */}
        {showSecModal && (
          <div style={styles.modalOverlay}>
            <div style={styles.modalContent}>
              <h3 style={{ marginBottom: "1rem" }}>{secForm.id ? "Edit Section" : "Add Section"}</h3>
              <form onSubmit={handleSaveSection}>
                <div className="form-group">
                  <label>Department *</label>
                  <select
                    value={secForm.department_id}
                    onChange={(e) => setSecForm({ ...secForm, department_id: e.target.value })}
                    required
                  >
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>{d.department_code} - {d.department_name}</option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label>Section Name *</label>
                  <input
                    type="text"
                    value={secForm.section_name}
                    onChange={(e) => setSecForm({ ...secForm, section_name: e.target.value })}
                    placeholder="e.g. CSE-A"
                    required
                  />
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem" }}>
                  <div className="form-group">
                    <label>Academic Year</label>
                    <input
                      type="text"
                      value={secForm.academic_year}
                      onChange={(e) => setSecForm({ ...secForm, academic_year: e.target.value })}
                    />
                  </div>
                  <div className="form-group">
                    <label>Semester</label>
                    <input
                      type="text"
                      value={secForm.semester}
                      onChange={(e) => setSecForm({ ...secForm, semester: e.target.value })}
                    />
                  </div>
                </div>
                <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem" }}>
                  <button type="button" className="btn btn-outline" onClick={() => setShowSecModal(false)}>Cancel</button>
                  <button type="submit" className="btn btn-primary">Save Section</button>
                </div>
              </form>
            </div>
          </div>
        )}

        {/* ── MODAL: Student Section Transfer ────────────────────── */}
        {transferModal.open && transferModal.student && (
          <div style={styles.modalOverlay}>
            <div style={styles.modalContent}>
              <h3 style={{ marginBottom: "0.5rem" }}>Transfer Student Section</h3>
              <p style={{ fontSize: "0.85rem", color: "var(--text-muted)", marginBottom: "1rem" }}>
                Student: <strong>{transferModal.student.name}</strong> ({transferModal.student.usn})<br />
                Current Section: <strong>{transferModal.student.section_name}</strong> ({transferModal.student.department_code})
              </p>
              <form onSubmit={handleTransferSubmit}>
                <div className="form-group">
                  <label>Select Target Section *</label>
                  <select
                    value={transferModal.new_section_id}
                    onChange={(e) => setTransferModal({ ...transferModal, new_section_id: e.target.value })}
                    required
                  >
                    <option value="">-- Choose New Section --</option>
                    {departments.map((d) => (
                      <optgroup key={d.id} label={d.department_name}>
                        {d.sections.map((s) => (
                          <option key={s.id} value={s.id}>{s.section_name} ({d.department_code})</option>
                        ))}
                      </optgroup>
                    ))}
                  </select>
                </div>
                <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem" }}>
                  <button type="button" className="btn btn-outline" onClick={() => setTransferModal({ open: false, student: null, new_section_id: "" })}>Cancel</button>
                  <button type="submit" className="btn btn-primary">Authorize Transfer</button>
                </div>
              </form>
            </div>
          </div>
        )}

        {/* ── MODAL: Faculty Assignment ─────────────────────────── */}
        {facultyModal.open && facultyModal.faculty && (
          <div style={styles.modalOverlay}>
            <div style={styles.modalContent}>
              <h3 style={{ marginBottom: "0.5rem" }}>Faculty Department & Section Permissions</h3>
              <p style={{ fontSize: "0.85rem", color: "var(--text-muted)", marginBottom: "1rem" }}>
                Assigning permissions for: <strong>Prof. {facultyModal.faculty.name}</strong> ({facultyModal.faculty.faculty_id})
              </p>
              <form onSubmit={handleFacultyAssignSubmit}>
                <div className="form-group">
                  <label>Department *</label>
                  <select
                    value={facultyModal.department_id}
                    onChange={(e) => setFacultyModal({ ...facultyModal, department_id: e.target.value, section_ids: [] })}
                    required
                  >
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>{d.department_code} - {d.department_name}</option>
                    ))}
                  </select>
                </div>

                <div className="form-group">
                  <label>Access Level *</label>
                  <select
                    value={facultyModal.permission_level}
                    onChange={(e) => setFacultyModal({ ...facultyModal, permission_level: e.target.value })}
                  >
                    <option value="department">🏛️ Department-Level (Access all sections in department)</option>
                    <option value="section">📍 Section-Level (Access only assigned sections below)</option>
                  </select>
                </div>

                {facultyModal.permission_level === "section" && (
                  <div className="form-group">
                    <label>Assign Sections</label>
                    <div style={{ maxHeight: "140px", overflowY: "auto", border: "1px solid var(--border)", borderRadius: "6px", padding: "0.5rem" }}>
                      {departments
                        .find((d) => d.id === parseInt(facultyModal.department_id))
                        ?.sections.map((s) => (
                          <label key={s.id} style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.85rem", marginBottom: "0.3rem" }}>
                            <input
                              type="checkbox"
                              checked={facultyModal.section_ids.includes(s.id)}
                              onChange={(e) => {
                                if (e.target.checked) {
                                  setFacultyModal({ ...facultyModal, section_ids: [...facultyModal.section_ids, s.id] });
                                } else {
                                  setFacultyModal({ ...facultyModal, section_ids: facultyModal.section_ids.filter((id) => id !== s.id) });
                                }
                              }}
                            />
                            {s.section_name}
                          </label>
                        ))}
                    </div>
                  </div>
                )}

                <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem", marginTop: "1rem" }}>
                  <button type="button" className="btn btn-outline" onClick={() => setFacultyModal({ open: false, faculty: null, department_id: "", permission_level: "department", section_ids: [] })}>Cancel</button>
                  <button type="submit" className="btn btn-primary">Save Assignment</button>
                </div>
              </form>
            </div>
          </div>
        )}
      </div>
    </>
  );
}

function TabBtn({ id, label, icon, active, onClick }) {
  const isSelected = active === id;
  return (
    <button
      onClick={() => onClick(id)}
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: "0.4rem",
        padding: "0.6rem 1rem",
        border: "none",
        borderBottom: isSelected ? "3px solid var(--primary)" : "3px solid transparent",
        background: "transparent",
        color: isSelected ? "var(--primary)" : "var(--text-muted)",
        fontWeight: isSelected ? 700 : 500,
        fontSize: "0.9rem",
        cursor: "pointer",
      }}
    >
      {icon} {label}
    </button>
  );
}

function StatCard({ label, value, color }) {
  return (
    <div className="card" style={{ padding: "1rem" }}>
      <p style={{ fontSize: "1.75rem", fontWeight: 800, color, lineHeight: 1 }}>{value}</p>
      <p style={{ color: "var(--text-muted)", fontSize: "0.78rem", marginTop: "0.3rem" }}>{label}</p>
    </div>
  );
}

const styles = {
  tabBar: {
    display: "flex",
    gap: "0.5rem",
    borderBottom: "1px solid var(--border)",
    marginBottom: "1.5rem",
    overflowX: "auto",
  },
  statsGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))",
    gap: "1rem",
  },
  table: {
    width: "100%",
    borderCollapse: "collapse",
    fontSize: "0.88rem",
    textAlign: "left",
  },
  modalOverlay: {
    position: "fixed",
    inset: 0,
    background: "rgba(0,0,0,0.4)",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    zIndex: 1000,
    padding: "1rem",
  },
  modalContent: {
    background: "#fff",
    borderRadius: "14px",
    padding: "1.75rem",
    width: "100%",
    maxWidth: "480px",
    boxShadow: "var(--shadow-lg)",
  },
};

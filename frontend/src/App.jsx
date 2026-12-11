/**
 * App.jsx
 * ────────
 * Root component. Defines all role-specific portal routes:
 *   /                     → Portal Selector (Student, Faculty, HOD)
 *   /login                → Portal Selector
 *   /student/login        → Dedicated Student Login
 *   /student/register     → Student Registration with Email OTP
 *   /register             → Student Registration
 *   /faculty/login        → Dedicated Faculty Login
 *   /hod/login            → Dedicated HOD Login
 *   /student/dashboard    → Student Dashboard (Student only)
 *   /student/submit       → Submit Synopsis PDF (Student only)
 *   /student/submission/:id → View Proposal Details & AI Similarity Report
 *   /faculty/dashboard    → Faculty Review Queue & FIFO Management (Faculty only)
 *   /faculty/review/:id   → Review Proposal (Faculty only)
 *   /hod/dashboard        → HOD Console & Management (HOD only)
 */

import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Toaster } from "react-hot-toast";

import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";

import PortalSelector     from "./pages/PortalSelector";
import StudentLogin       from "./pages/student/StudentLogin";
import FacultyLogin       from "./pages/faculty/FacultyLogin";
import HODLogin           from "./pages/hod/HODLogin";
import Register           from "./pages/Register";

import StudentDashboard   from "./pages/student/Dashboard";
import SubmitProject      from "./pages/student/SubmitProject";
import SubmissionDetail   from "./pages/student/SubmissionDetail";

import FacultyDashboard   from "./pages/faculty/FacultyDashboard";
import ReviewSubmission   from "./pages/faculty/ReviewSubmission";

import HODDashboard       from "./pages/hod/HODDashboard";
import AdminDashboard     from "./pages/admin/AdminDashboard";

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        {/* Toast notifications */}
        <Toaster
          position="top-right"
          toastOptions={{
            style: { fontFamily: "Inter, sans-serif", fontSize: "0.88rem" },
            success: { duration: 3000 },
            error:   { duration: 5000 },
          }}
        />

        <Routes>
          {/* Public Portal Selection & Logins */}
          <Route path="/"                 element={<PortalSelector />} />
          <Route path="/login"            element={<PortalSelector />} />
          <Route path="/student/login"    element={<StudentLogin />} />
          <Route path="/faculty/login"    element={<FacultyLogin />} />
          <Route path="/hod/login"        element={<HODLogin />} />
          <Route path="/register"         element={<Register />} />
          <Route path="/student/register" element={<Register />} />

          {/* Student Portal Routes */}
          <Route
            path="/student/dashboard"
            element={
              <ProtectedRoute allowedRoles={["student"]}>
                <StudentDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/student/submit"
            element={
              <ProtectedRoute allowedRoles={["student"]}>
                <SubmitProject />
              </ProtectedRoute>
            }
          />
          <Route
            path="/student/submission/:id"
            element={
              <ProtectedRoute allowedRoles={["student"]}>
                <SubmissionDetail />
              </ProtectedRoute>
            }
          />

          {/* Faculty Portal Routes */}
          <Route
            path="/faculty/dashboard"
            element={
              <ProtectedRoute allowedRoles={["faculty"]}>
                <FacultyDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/faculty/review/:id"
            element={
              <ProtectedRoute allowedRoles={["faculty"]}>
                <ReviewSubmission />
              </ProtectedRoute>
            }
          />

          {/* HOD Portal Routes */}
          <Route
            path="/hod/dashboard"
            element={
              <ProtectedRoute allowedRoles={["hod"]}>
                <HODDashboard />
              </ProtectedRoute>
            }
          />

          {/* Optional Admin Console */}
          <Route
            path="/admin/dashboard"
            element={
              <ProtectedRoute allowedRoles={["admin", "hod"]}>
                <AdminDashboard />
              </ProtectedRoute>
            }
          />

          {/* 404 fallback */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

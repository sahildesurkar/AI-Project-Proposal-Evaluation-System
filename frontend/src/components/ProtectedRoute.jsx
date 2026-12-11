/**
 * components/ProtectedRoute.jsx
 * ──────────────────────────────
 * Wraps routes that require portal-specific authentication.
 * Enforces strict role isolation:
 *   - Students cannot access Faculty or HOD routes.
 *   - Faculty cannot access HOD routes.
 *   - HOD cannot access other roles inappropriately.
 */

import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ children, allowedRoles }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div style={{ display: "flex", justifyContent: "center", alignItems: "center", height: "60vh" }}>
        <div className="spinner" />
      </div>
    );
  }

  // Not logged in → redirect to portal selection
  if (!user) return <Navigate to="/" replace />;

  // Enforce allowed roles
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    if (user.role === "hod") {
      return <Navigate to="/hod/dashboard" replace />;
    } else if (user.role === "faculty") {
      return <Navigate to="/faculty/dashboard" replace />;
    } else {
      return <Navigate to="/student/dashboard" replace />;
    }
  }

  return children;
}

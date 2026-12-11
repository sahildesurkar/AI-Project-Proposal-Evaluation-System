/**
 * context/AuthContext.jsx
 * ────────────────────────
 * React Context for authentication state, user role, and department/section context.
 * Supports independent Student, Faculty, and HOD portals.
 */

import { createContext, useContext, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    const stored = localStorage.getItem("user");
    if (stored) {
      try {
        setUser(JSON.parse(stored));
      } catch {
        localStorage.removeItem("user");
      }
    }
    setLoading(false);
  }, []);

  function login(tokenData) {
    localStorage.setItem("token", tokenData.access_token);
    const userObj = {
      id: tokenData.user_id,
      name: tokenData.name,
      role: tokenData.role,
      usn: tokenData.usn || null,
      faculty_code: tokenData.faculty_code || null,
      hod_code: tokenData.hod_code || null,
      department_id: tokenData.department_id,
      department_code: tokenData.department_code,
      department_name: tokenData.department_name,
      section_name: tokenData.section_name,
      permission_level: tokenData.permission_level,
    };
    localStorage.setItem("user", JSON.stringify(userObj));
    setUser(userObj);

    if (tokenData.role === "hod") {
      navigate("/hod/dashboard");
    } else if (tokenData.role === "faculty") {
      navigate("/faculty/dashboard");
    } else {
      navigate("/student/dashboard");
    }
  }

  function logout(redirectPath = "/") {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    setUser(null);
    navigate(redirectPath);
  }

  return (
    <AuthContext.Provider value={{ user, setUser, login, logout, loading }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

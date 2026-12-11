/**
 * api/axios.js
 * ─────────────
 * Central Axios instance. 
 * - Base URL points to the FastAPI backend.
 * - Request interceptor automatically attaches the JWT token.
 * - Response interceptor redirects to login on 401 errors.
 */

import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || `http://${window.location.hostname}:8000`,   // Dynamic backend host (works on localhost, LAN IP, or deployed URL)
  //  baseURL: import.meta.env.VITE_API_URL || `https://3g50w43v-8000.inc1.devtunnels.ms/`,
  headers: { "Content-Type": "application/json" },
});

// ── Request Interceptor ───────────────────────────────────────────
// Before every request, read the token from localStorage and add it
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ── Response Interceptor ──────────────────────────────────────────
// If the server returns 401 (token expired), clear storage and redirect
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("token");
      localStorage.removeItem("user");
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

export default api;

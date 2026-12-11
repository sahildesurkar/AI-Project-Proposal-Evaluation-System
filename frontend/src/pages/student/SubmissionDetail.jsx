/**
 * pages/student/SubmissionDetail.jsx
 * ────────────────────────────────────
 * Complete detail view for a student proposal:
 * - Department, Section, Academic Year, Semester
 * - Synopsis PDF download link
 * - Structured extracted sections
 * - Department-wide Similarity Report
 * - Faculty Review decision & comments
 */

import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { toast } from "react-hot-toast";
import { ArrowLeft, FileDown, Building2, Clock, CheckCircle2, XCircle, AlertCircle } from "lucide-react";
import Navbar from "../../components/Navbar";
import SimilarityResultCard from "../../components/SimilarityResultCard";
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

export default function SubmissionDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  useEffect(() => {
    fetchDetail();
  }, [id]);

  async function fetchDetail() {
    try {
      const { data: res } = await api.get(`/submissions/${id}`);
      setData(res);
    } catch {
      toast.error("Failed to load submission details.");
    } finally {
      setLoading(false);
    }
  }

  async function handleDownloadPDF() {
    setDownloadingPdf(true);
    try {
      const res = await api.get(`/submissions/download-pdf/${id}`, {
        responseType: "blob",
      });
      const blob = new Blob([res.data], { type: "application/pdf" });
      const blobUrl = URL.createObjectURL(blob);
      const newTab = window.open(blobUrl, "_blank");
      if (!newTab || newTab.closed || typeof newTab.closed === "undefined") {
        const a = document.createElement("a");
        a.href = blobUrl;
        a.download = `Synopsis_${id}.pdf`;
        a.target = "_blank";
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
      }
    } catch (err) {
      const token = localStorage.getItem("token");
      if (token) {
        window.open(`http://localhost:8000/submissions/download-pdf/${id}?token=${token}`, "_blank");
      } else {
        toast.error("Failed to open synopsis PDF: " + (err.response?.data?.detail || err.message));
      }
    } finally {
      setDownloadingPdf(false);
    }
  }

  if (loading) {
    return (
      <>
        <Navbar />
        <div style={{ display: "flex", justifyContent: "center", padding: "5rem" }}>
          <div className="spinner" />
        </div>
      </>
    );
  }

  if (!data) return null;

  const { submission, similarity_report, existing_review } = data;
  const cfg = statusConfig[submission.status] || { label: submission.status, cls: "badge-gray" };

  const resultForCard = similarity_report
    ? {
        submission_id: submission.id,
        department_code: submission.department_code,
        top_score: similarity_report.top_score || 0,
        top_score_percent: similarity_report.top_score_percent || "0.0%",
        verdict: similarity_report.verdict || "unique",
        verdict_label:
          similarity_report.verdict === "rejected_by_ai" || (similarity_report.top_score >= 0.60)
            ? `🔴 Automatically Rejected by AI — Similarity (${((similarity_report.top_score || 0) * 100).toFixed(1)}%) meets or exceeds the 60% threshold`
            : similarity_report.verdict === "unique"
            ? "✅ Likely Unique — Eligible for Faculty Approval"
            : "⚠️ Moderate Similarity Detected — Eligible for Faculty Review",
        top_matches: similarity_report.top_matches || [],
        llm_explanation: similarity_report.llm_explanation,
        suggestions: similarity_report.suggestions,
        disclaimer:
          "This similarity check was executed across all sections of your department. Final approval decision remains with the faculty.",
      }
    : null;

  return (
    <>
      <Navbar />
      <div className="page-wrapper">
        <button
          className="btn btn-ghost"
          onClick={() => navigate("/student/dashboard")}
          style={{ marginBottom: "1rem" }}
        >
          <ArrowLeft size={16} /> Back to Dashboard
        </button>

        {/* Title & Status */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.5rem", flexWrap: "wrap", gap: "0.5rem" }}>
          <div>
            <h1 className="page-title">{submission.title}</h1>
            <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.25rem", alignItems: "center", flexWrap: "wrap" }}>
              <span className="badge badge-purple">
                <Building2 size={12} style={{ marginRight: "3px" }} />
                {submission.department_code} • {submission.section_name}
              </span>
              <span className="badge badge-gray">
                {submission.academic_year} (Sem {submission.semester})
              </span>
              {submission.queue_position && (
                <span className="badge badge-yellow">
                  <Clock size={12} style={{ marginRight: "3px" }} />
                  FIFO Queue: #{submission.queue_position}
                </span>
              )}
            </div>
          </div>
          <span className={`badge ${cfg.cls}`} style={{ fontSize: "0.9rem", padding: "0.4rem 0.9rem" }}>
            {cfg.label}
          </span>
        </div>

        {/* PDF Download Button (if uploaded) */}
        {submission.synopsis_pdf_path && (
          <div style={{ marginBottom: "1.25rem" }}>
            <button
              className="btn btn-outline"
              onClick={handleDownloadPDF}
              disabled={downloadingPdf}
              style={{ fontSize: "0.85rem", display: "flex", alignItems: "center", gap: "0.4rem" }}
            >
              <FileDown size={16} />
              {downloadingPdf ? "Loading Synopsis..." : "View / Download Original Synopsis PDF"}
            </button>
          </div>
        )}

        {/* Faculty Review Feedback (if available) */}
        {existing_review && existing_review.decision && (
          <div className="card" style={{
            marginBottom: "1.25rem",
            borderLeft: `4px solid ${existing_review.decision === "approved" ? "var(--success)" : "var(--danger)"}`,
            background: existing_review.decision === "approved" ? "#f0fdf4" : "#fef2f2",
          }}>
            <h3 style={{ fontSize: "0.95rem", fontWeight: 700, marginBottom: "0.3rem", display: "flex", alignItems: "center", gap: "0.4rem" }}>
              {existing_review.decision === "approved" ? <CheckCircle2 size={18} color="var(--success)" /> : <XCircle size={18} color="var(--danger)" />}
              Faculty Evaluation: {existing_review.decision.toUpperCase()}
            </h3>
            {existing_review.comments && (
              <p style={{ fontSize: "0.88rem", marginTop: "0.3rem", lineHeight: 1.6 }}>
                <strong>Remarks:</strong> {existing_review.comments}
              </p>
            )}
            <p style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginTop: "0.4rem" }}>
              Reviewed on {new Date(existing_review.reviewed_at).toLocaleDateString("en-IN")}
            </p>
          </div>
        )}

        {/* AI Automatic Rejection Banner (if rejected by AI) */}
        {submission.status === "rejected_by_ai" && (
          <div className="card" style={{
            marginBottom: "1.25rem",
            borderLeft: "4px solid #ef4444",
            background: "#fef2f2",
          }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.4rem" }}>
              <XCircle size={22} color="#dc2626" />
              <h3 style={{ fontSize: "1rem", fontWeight: 700, color: "#991b1b" }}>
                AI Automatic Rejection (Threshold ≥ 60%)
              </h3>
            </div>
            <p style={{ fontSize: "0.9rem", color: "#b91c1c", lineHeight: 1.6 }}>
              {submission.rejection_reason || "Your project has been automatically rejected because its similarity score meets or exceeds the allowed 60% threshold. Please review the similarity report below and submit a substantially different project proposal."}
            </p>
            <div style={{ display: "flex", gap: "1rem", marginTop: "0.6rem", fontSize: "0.8rem", color: "#7f1d1d", flexWrap: "wrap" }}>
              <span><strong>Rejection Type:</strong> AI Automatic Rejection</span>
              <span>•</span>
              <span><strong>Similarity Score:</strong> {submission.top_score_percent || "≥ 60.0%"}</span>
              {submission.rejection_timestamp && (
                <>
                  <span>•</span>
                  <span><strong>Timestamp:</strong> {new Date(submission.rejection_timestamp).toLocaleString("en-IN")}</span>
                </>
              )}
            </div>
            <p style={{ fontSize: "0.8rem", color: "#6b7280", marginTop: "0.6rem", fontStyle: "italic" }}>
              * Note: This rejection was performed automatically by the AI system based on semantic similarity against existing department proposals, not by faculty.
            </p>
          </div>
        )}

        {/* Faculty Rejection Banner */}
        {submission.status === "rejected_by_faculty" && !existing_review && (
          <div className="card" style={{
            marginBottom: "1.25rem",
            borderLeft: "4px solid #f43f5e",
            background: "#fff1f2",
          }}>
            <h3 style={{ fontSize: "0.95rem", fontWeight: 700, color: "#9f1239", marginBottom: "0.3rem" }}>
              ❌ Rejected by Faculty Review
            </h3>
            <p style={{ fontSize: "0.88rem", color: "#be123c", lineHeight: 1.6 }}>
              {submission.rejection_reason || "This proposal was reviewed and rejected by faculty."}
            </p>
          </div>
        )}

        {/* Extracted Synopsis Details */}
        <div className="card" style={{ marginBottom: "1.25rem" }}>
          <h2 style={{ fontSize: "1rem", fontWeight: 700, marginBottom: "1rem", borderBottom: "1px solid var(--border)", paddingBottom: "0.5rem" }}>
            Extracted Project Details
          </h2>
          <Section label="Problem Statement" text={submission.problem_stmt} />
          {submission.objectives && <Section label="Objectives" text={submission.objectives} />}
          {submission.proposed_soln && <Section label="Proposed Solution" text={submission.proposed_soln} />}
          {submission.key_features && <Section label="Key Features" text={submission.key_features} />}
          {submission.methodology && <Section label="Methodology" text={submission.methodology} />}
          {submission.technologies && <Section label="Technologies & Tools" text={submission.technologies} />}
          {submission.keywords && <Section label="Important Keywords" text={submission.keywords} />}
          {submission.domain && <Section label="Application Domain" text={submission.domain} />}
          {submission.expected_outcomes && <Section label="Expected Outcomes" text={submission.expected_outcomes} />}
        </div>

        {/* AI Similarity Report */}
        {resultForCard && (
          <>
            <h2 style={{ fontWeight: 700, fontSize: "1.05rem", marginBottom: "1rem" }}>
              Department-Wide AI Similarity Report
            </h2>
            <SimilarityResultCard result={resultForCard} />
          </>
        )}
      </div>
    </>
  );
}

function Section({ label, text }) {
  return (
    <div style={{ marginBottom: "1rem" }}>
      <p style={{ fontWeight: 600, fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "0.2rem" }}>
        {label}
      </p>
      <p style={{ lineHeight: 1.7, fontSize: "0.92rem", whiteSpace: "pre-wrap" }}>{text}</p>
    </div>
  );
}

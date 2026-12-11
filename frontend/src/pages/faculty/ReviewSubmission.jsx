/**
 * pages/faculty/ReviewSubmission.jsx
 * ────────────────────────────────────
 * Faculty review page with concurrent review lock,
 * synopsis PDF access, extracted sections review,
 * department-wide similarity report, and decision handling.
 */

import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { toast } from "react-hot-toast";
import {
  ArrowLeft,
  CheckCircle,
  RefreshCw,
  XCircle,
  FileDown,
  Building2,
  Lock,
  Unlock,
  AlertTriangle,
  Clock,
} from "lucide-react";
import Navbar from "../../components/Navbar";
import SimilarityResultCard from "../../components/SimilarityResultCard";
import api from "../../api/axios";

export default function ReviewSubmission() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [lockedByMe, setLockedByMe] = useState(false);
  const [lockWarning, setLockWarning] = useState(null);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const [decision, setDecision] = useState("");
  const [comments, setComments] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    fetchDetailAndLock();
    // Cleanup: release lock on page leave if not submitted
    return () => {
      api.post(`/faculty/unlock/${id}`).catch(() => {});
    };
  }, [id]);

  async function fetchDetailAndLock() {
    setLoading(true);
    try {
      const { data: res } = await api.get(`/faculty/submissions/${id}`);
      setData(res);

      if (res.existing_review?.decision) {
        setDecision(res.existing_review.decision);
        setComments(res.existing_review.comments || "");
      }

      // Try acquiring review lock only if not rejected by AI
      if (res.submission?.status !== "rejected_by_ai") {
        try {
          await api.post(`/faculty/lock/${id}`);
          setLockedByMe(true);
        } catch (lockErr) {
          if (lockErr.response?.status === 409 || lockErr.response?.status === 400) {
            setLockWarning(lockErr.response.data.detail);
          }
        }
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to load submission.");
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

  async function handleSubmitReview() {
    if (!decision) {
      toast.error("Please select a review decision.");
      return;
    }
    if (decision !== "approved" && !comments.trim()) {
      toast.error("Please provide remarks/feedback for the student.");
      return;
    }

    setSubmitting(true);
    try {
      await api.post(`/faculty/review/${id}`, { decision, comments });
      const labels = {
        approved: "Proposal Approved ✅ (Other student proposals auto-closed)",
        rejected: "Proposal Rejected ❌",
        revision_requested: "Revision Requested ⚠️",
      };
      toast.success(labels[decision] || "Review submitted successfully!");
      navigate("/faculty/dashboard");
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to submit review.");
    } finally {
      setSubmitting(false);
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

  const { submission, student, similarity_report } = data;

  const resultForCard = similarity_report
    ? {
        submission_id: submission.id,
        department_code: submission.department_code,
        top_score: similarity_report.top_score || 0,
        top_score_percent: similarity_report.top_score_percent || "0.0%",
        verdict: similarity_report.verdict || "unique",
        verdict_label:
          similarity_report.verdict === "unique"
            ? "✅ Likely Unique — Eligible for Approval"
            : similarity_report.verdict === "similar"
            ? "⚠️ Similar Ideas Detected — Review Suggested"
            : "🔴 High Similarity Detected",
        top_matches: similarity_report.top_matches || [],
        llm_explanation: similarity_report.llm_explanation,
        suggestions: similarity_report.suggestions,
        disclaimer:
          "This similarity check was executed across all sections of the student's department. Advisory only.",
      }
    : null;

  return (
    <>
      <Navbar />
      <div className="page-wrapper">
        <button
          className="btn btn-ghost"
          onClick={() => navigate("/faculty/dashboard")}
          style={{ marginBottom: "1rem" }}
        >
          <ArrowLeft size={16} /> Back to FIFO Queue
        </button>

        {/* Lock warning banner if another faculty locked it */}
        {lockWarning && (
          <div style={{
            background: "#fffbeb",
            border: "1px solid #fde68a",
            borderRadius: "10px",
            padding: "0.85rem 1rem",
            marginBottom: "1rem",
            display: "flex",
            alignItems: "center",
            gap: "0.6rem",
            color: "#92400e",
            fontSize: "0.9rem",
          }}>
            <AlertTriangle size={20} />
            <span>⚠️ {lockWarning}</span>
          </div>
        )}

        {/* Header Title & Student Meta */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.75rem", flexWrap: "wrap", gap: "0.5rem" }}>
          <div>
            <h1 className="page-title">{submission.title}</h1>
            <p style={{ color: "var(--text-muted)", fontSize: "0.88rem", marginTop: "0.2rem" }}>
              Student: <strong>{student.name}</strong> ({student.usn}) • {student.email}
            </p>
            <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.35rem", alignItems: "center", flexWrap: "wrap" }}>
              <span className="badge badge-purple">
                <Building2 size={12} style={{ marginRight: "3px" }} />
                {student.department} • {student.section}
              </span>
              <span className="badge badge-gray">
                {student.academic_year} (Sem {student.semester})
              </span>
              {submission.queue_position && (
                submission.queue_position === 1 ? (
                  <span className="badge badge-green" style={{ display: "flex", alignItems: "center", gap: "3px", fontWeight: 700 }}>
                    <Clock size={11} /> Queue #1 (Current / Next to review)
                  </span>
                ) : (
                  <span className="badge badge-yellow" style={{ display: "flex", alignItems: "center", gap: "3px" }}>
                    <Clock size={11} /> Queue #{submission.queue_position} (Waiting)
                  </span>
                )
              )}
              {lockedByMe && (
                <span className="badge badge-green" style={{ display: "flex", alignItems: "center", gap: "3px" }}>
                  <Lock size={11} /> Locked for Your Review
                </span>
              )}
            </div>
          </div>

          {/* Original PDF download */}
          {submission.synopsis_pdf_path && (
            <button
              className="btn btn-outline"
              onClick={handleDownloadPDF}
              disabled={downloadingPdf}
              style={{ fontSize: "0.85rem", display: "flex", alignItems: "center", gap: "0.4rem" }}
            >
              <FileDown size={16} />
              {downloadingPdf ? "Loading Synopsis..." : "View Synopsis PDF"}
            </button>
          )}
        </div>

        {/* Extracted Project Details */}
        <div className="card" style={{ marginBottom: "1.25rem" }}>
          <h2 style={{ fontSize: "1rem", fontWeight: 700, marginBottom: "0.85rem", borderBottom: "1px solid var(--border)", paddingBottom: "0.4rem" }}>
            Extracted Project Details
          </h2>
          <Section label="Problem Statement" text={submission.problem_stmt} />
          {submission.objectives && <Section label="Objectives" text={submission.objectives} />}
          {submission.proposed_soln && <Section label="Proposed Solution" text={submission.proposed_soln} />}
          {submission.key_features && <Section label="Key Features" text={submission.key_features} />}
          {submission.methodology && <Section label="Methodology" text={submission.methodology} />}
          {submission.technologies && <Section label="Technologies Used" text={submission.technologies} />}
          {submission.keywords && <Section label="Important Keywords" text={submission.keywords} />}
          {submission.domain && <Section label="Domain" text={submission.domain} />}
          {submission.expected_outcomes && <Section label="Expected Outcomes" text={submission.expected_outcomes} />}
        </div>

        {/* AI Similarity Report */}
        {resultForCard && (
          <div style={{ marginBottom: "1.5rem" }}>
            <h2 style={{ fontWeight: 700, fontSize: "1.05rem", marginBottom: "1rem" }}>
              Department-Wide AI Similarity Report
            </h2>
            <SimilarityResultCard result={resultForCard} />
          </div>
        )}

        {/* Faculty Review Decision Panel or AI Rejection Notice */}
        {submission.status === "rejected_by_ai" ? (
          <div className="card" style={{ borderLeft: "4px solid #ef4444", background: "#fef2f2" }}>
            <h2 style={{ fontSize: "1.05rem", fontWeight: 700, color: "#991b1b", marginBottom: "0.4rem", display: "flex", alignItems: "center", gap: "0.4rem" }}>
              <XCircle size={18} color="#dc2626" /> Read-Only Mode: AI Automatic Rejection (Threshold ≥ 60%)
            </h2>
            <p style={{ fontSize: "0.88rem", color: "#b91c1c", lineHeight: 1.6 }}>
              {submission.rejection_reason || "This proposal exceeded the allowed 60% similarity threshold. Faculty review and approval are disabled for AI-rejected projects."}
            </p>
            <div style={{ marginTop: "1rem" }}>
              <button className="btn btn-outline" onClick={() => navigate("/faculty/dashboard")}>
                Return to Faculty Dashboard
              </button>
            </div>
          </div>
        ) : submission.queue_position && submission.queue_position > 1 ? (
          <div className="card" style={{ borderLeft: "4px solid #f59e0b", background: "#fffbeb" }}>
            <h2 style={{ fontSize: "1.05rem", fontWeight: 700, color: "#92400e", marginBottom: "0.4rem", display: "flex", alignItems: "center", gap: "0.4rem" }}>
              <Clock size={18} color="#d97706" /> FIFO Queue Order: Queue #{submission.queue_position} (Waiting)
            </h2>
            <p style={{ fontSize: "0.88rem", color: "#b45309", lineHeight: 1.6 }}>
              Proposals must be reviewed in FIFO order. Earlier pending submissions in your department must be reviewed and decided before this proposal can be evaluated or approved.
            </p>
            <div style={{ marginTop: "1rem" }}>
              <button className="btn btn-outline" onClick={() => navigate("/faculty/dashboard")}>
                Return to Faculty FIFO Queue
              </button>
            </div>
          </div>
        ) : (
          <div className="card" style={{ borderTop: "3px solid var(--primary)" }}>
            <h2 style={{ fontWeight: 700, fontSize: "1.05rem", marginBottom: "0.5rem" }}>
              Faculty Evaluation & Decision
            </h2>
            <p style={{ color: "var(--text-muted)", fontSize: "0.82rem", marginBottom: "1rem" }}>
              Note: Approving this project proposal will automatically close any other pending or under-review proposals by this student.
            </p>

            {/* Decision Radio/Buttons */}
            <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", marginBottom: "1.25rem" }}>
              <DecisionBtn
                label="Approve Proposal"
                icon={<CheckCircle size={16} />}
                value="approved"
                selected={decision}
                onClick={() => setDecision("approved")}
                colorClass="btn-success"
              />
              <DecisionBtn
                label="Request Revision"
                icon={<RefreshCw size={16} />}
                value="revision_requested"
                selected={decision}
                onClick={() => setDecision("revision_requested")}
                colorClass="btn-warning"
              />
              <DecisionBtn
                label="Reject Proposal"
                icon={<XCircle size={16} />}
                value="rejected"
                selected={decision}
                onClick={() => setDecision("rejected")}
                colorClass="btn-danger"
              />
            </div>

            {/* Comments */}
            <div className="form-group">
              <label>
                Faculty Remarks / Feedback {decision !== "approved" && <span style={{ color: "var(--danger)" }}>*</span>}
              </label>
              <textarea
                placeholder="Provide constructive feedback, reasons for decision, or areas to differentiate..."
                value={comments}
                onChange={(e) => setComments(e.target.value)}
                rows={3}
              />
            </div>

            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem" }}>
              <button
                className="btn btn-outline"
                onClick={() => navigate("/faculty/dashboard")}
              >
                Cancel
              </button>
              <button
                className="btn btn-primary"
                onClick={handleSubmitReview}
                disabled={submitting || !decision}
                style={{ padding: "0.65rem 2rem" }}
              >
                {submitting ? "Submitting Decision…" : "Submit Final Decision"}
              </button>
            </div>
          </div>
        )}
      </div>
    </>
  );
}

function Section({ label, text }) {
  return (
    <div style={{ marginBottom: "0.9rem" }}>
      <p style={{ fontWeight: 600, fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "0.2rem" }}>
        {label}
      </p>
      <p style={{ lineHeight: 1.65, fontSize: "0.92rem", whiteSpace: "pre-wrap" }}>{text}</p>
    </div>
  );
}

function DecisionBtn({ label, icon, value, selected, onClick, colorClass }) {
  const isSelected = selected === value;
  return (
    <button
      type="button"
      className={`btn ${isSelected ? colorClass : "btn-outline"}`}
      onClick={onClick}
      style={{
        outline: isSelected ? "2px solid currentColor" : "none",
        outlineOffset: "2px",
      }}
    >
      {icon} {label}
    </button>
  );
}

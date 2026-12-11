/**
 * pages/student/SubmitProject.jsx
 * ────────────────────────────────
 * PDF Synopsis Upload and AI Information Extraction Workflow:
 * 1. Student uploads synopsis PDF.
 * 2. PyMuPDF / OCR extracts Title, Problem Statement, Objectives, Solution,
 *    Methodology, Tech Stack, Features, Domain, and Outcomes.
 * 3. Student reviews & confirms extracted details.
 * 4. Submission is saved with student's Department & Section.
 * 5. Department-Wide AI similarity check is executed.
 * 6. Proposal enters the Department FIFO Approval Queue.
 */

import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "react-hot-toast";
import {
  UploadCloud,
  FileText,
  CheckCircle,
  AlertCircle,
  Brain,
  Send,
  ArrowLeft,
  Sparkles,
  Lock,
} from "lucide-react";
import Navbar from "../../components/Navbar";
import SimilarityResultCard from "../../components/SimilarityResultCard";
import { useAuth } from "../../context/AuthContext";
import api from "../../api/axios";

export default function SubmitProject() {
  const navigate = useNavigate();
  const { user } = useAuth();

  // Locked State for students with an approved project
  const [hasApprovedProject, setHasApprovedProject] = useState(false);
  const [approvedProjectTitle, setApprovedProjectTitle] = useState("");
  const [checkingApproval, setCheckingApproval] = useState(true);

  // Workflow steps: "upload" → "extracting" → "confirm" → "analyzing" → "result"
  const [step, setStep] = useState("upload");

  // PDF file state
  const [file, setFile] = useState(null);

  // Extracted & confirmed proposal state (The 9 Structured Key Points)
  const [proposal, setProposal] = useState({
    title: "",
    problem_stmt: "",
    proposed_soln: "",
    objectives: "",
    key_features: "",
    methodology: "",
    technologies: "",
    expected_outcomes: "",
    keywords: "",
    synopsis_pdf_path: "",
  });

  // Final result state
  const [result, setResult] = useState(null);
  const [submissionId, setSubmissionId] = useState(null);

  useEffect(() => {
    async function checkApprovalStatus() {
      try {
        const { data } = await api.get("/submissions/");
        const approvedSub = data.find((s) => s.status === "approved");
        if (approvedSub) {
          setHasApprovedProject(true);
          setApprovedProjectTitle(approvedSub.title);
        } else if (user?.project_id) {
          setHasApprovedProject(true);
        }
      } catch (err) {
        if (user?.project_id) setHasApprovedProject(true);
      } finally {
        setCheckingApproval(false);
      }
    }
    checkApprovalStatus();
  }, [user]);

  function handleFileSelect(e) {
    const selected = e.target.files[0];
    if (selected) {
      if (!selected.name.toLowerCase().endsWith(".pdf")) {
        toast.error("Please upload a valid PDF document (.pdf)");
        return;
      }
      if (selected.size > 15 * 1024 * 1024) {
        toast.error("File size exceeds 15 MB limit.");
        return;
      }
      setFile(selected);
    }
  }

  // Step 1: Upload PDF and call extraction API
  async function handleExtractPDF() {
    if (!file) {
      toast.error("Please select a synopsis PDF file first.");
      return;
    }

    setStep("extracting");
    const formData = new FormData();
    formData.append("file", file);

    try {
      const { data } = await api.post("/submissions/extract-synopsis", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });

      setProposal({
        title: data.title || "",
        problem_stmt: data.problem_stmt || "",
        proposed_soln: data.proposed_soln || "",
        objectives: data.objectives || "",
        key_features: data.key_features || "",
        methodology: data.methodology || "",
        technologies: data.technologies || "",
        expected_outcomes: data.expected_outcomes || "",
        keywords: data.keywords || "",
        synopsis_pdf_path: data.file_path || "",
      });

      toast.success("Synopsis extracted successfully! Please review the details.");
      setStep("confirm");
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to extract synopsis from PDF.");
      setStep("upload");
    }
  }

  function handleFieldChange(e) {
    setProposal({ ...proposal, [e.target.name]: e.target.value });
  }

  // Step 2: Confirm extracted details and run Department AI similarity check
  async function handleFinalSubmit(e) {
    e.preventDefault();

    if (!proposal.title.trim()) {
      toast.error("Project Title is required.");
      return;
    }
    if (!proposal.problem_stmt.trim() || proposal.problem_stmt.trim().split(/\s+/).length < 10) {
      toast.error("Problem statement must be at least 10 words.");
      return;
    }

    setStep("analyzing");
    try {
      // 1. Submit proposal
      const { data: sub } = await api.post("/submissions/submit-synopsis", proposal);
      setSubmissionId(sub.id);

      // 2. Fetch completed similarity report
      const { data: detailData } = await api.get(`/submissions/${sub.id}`);
      const simReport = detailData.similarity_report;
      const isRejected = sub.status === "rejected_by_ai" || (simReport && simReport.top_score >= 0.60);

      const cardResult = {
        submission_id: sub.id,
        department_code: sub.department_code,
        top_score: simReport ? simReport.top_score : 0,
        top_score_percent: simReport ? simReport.top_score_percent : "0.0%",
        verdict: isRejected ? "rejected_by_ai" : (simReport ? simReport.verdict : "unique"),
        verdict_label: isRejected
          ? `🔴 Automatically Rejected by AI — Similarity (${simReport?.top_score_percent || "≥60%"}) meets or exceeds the 60% threshold`
          : simReport && simReport.verdict === "unique"
          ? "✅ Likely Unique — Eligible for Faculty Approval"
          : "⚠️ Moderate Similarity Detected — Eligible for Faculty Review",
        top_matches: simReport ? simReport.top_matches : [],
        llm_explanation: simReport ? simReport.llm_explanation : null,
        suggestions: simReport ? simReport.suggestions : null,
        disclaimer:
          "This similarity check was executed across all sections of your department. Projects with similarity ≥60% are automatically rejected by AI.",
      };

      setResult(cardResult);
      setStep("result");
      if (isRejected) {
        toast.error("Proposal automatically rejected by AI (Similarity ≥ 60%). Please review report.");
      } else {
        toast.success(`Proposal accepted & entered into Department FIFO Queue (Queue #${sub.queue_position || 1})!`);
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to submit proposal.");
      setStep("confirm");
    }
  }

  // ── Render: Extracting Spinner ─────────────────────────────────
  if (step === "extracting") {
    return (
      <>
        <Navbar />
        <div className="page-wrapper" style={{ textAlign: "center", paddingTop: "5rem" }}>
          <div className="spinner" style={{ margin: "0 auto 1.5rem" }} />
          <h2 style={{ fontWeight: 700, marginBottom: "0.5rem" }}>
            Extracting Synopsis with AI…
          </h2>
          <p style={{ color: "var(--text-muted)", maxWidth: "480px", margin: "0 auto" }}>
            Parsing document structure, extracting Problem Statement, Objectives, Methodology,
            and Tech Stack via PyMuPDF.
          </p>
        </div>
      </>
    );
  }

  // ── Render: Analyzing Spinner ──────────────────────────────────
  if (step === "analyzing") {
    return (
      <>
        <Navbar />
        <div className="page-wrapper" style={{ textAlign: "center", paddingTop: "5rem" }}>
          <div className="spinner" style={{ margin: "0 auto 1.5rem" }} />
          <h2 style={{ fontWeight: 700, marginBottom: "0.5rem" }}>
            Running Department-Wide AI Similarity Check…
          </h2>
          <p style={{ color: "var(--text-muted)", maxWidth: "500px", margin: "0 auto" }}>
            Comparing weighted semantics across all sections of your department using Sentence-BERT embeddings.
          </p>
        </div>
      </>
    );
  }

  // ── Render: Similarity Results ─────────────────────────────────
  if (step === "result" && result) {
    return (
      <>
        <Navbar />
        <div className="page-wrapper">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
            <div>
              <h1 className="page-title">Department Similarity Analysis</h1>
              <p className="page-subtitle">
                Department: <strong>{result.department_code}</strong> • Cross-Section Evaluation
              </p>
            </div>
            <span className={`badge ${result.verdict === "rejected_by_ai" ? "badge-red" : "badge-purple"}`} style={{ fontSize: "0.85rem", padding: "0.4rem 0.8rem" }}>
              {result.verdict === "rejected_by_ai" ? "Status: Rejected by AI" : "Queue Status: Waiting for Review"}
            </span>
          </div>

          <SimilarityResultCard result={result} />

          <div style={{ display: "flex", gap: "0.75rem", marginTop: "1.75rem", flexWrap: "wrap" }}>
            <button
              className="btn btn-primary"
              onClick={() => navigate("/student/dashboard")}
            >
              Go to My Dashboard
            </button>
            <button
              className="btn btn-outline"
              onClick={() => {
                setStep("upload");
                setFile(null);
                setResult(null);
              }}
            >
              Submit Another Proposal
            </button>
            {submissionId && (
              <button
                className="btn btn-ghost"
                onClick={() => navigate(`/student/submission/${submissionId}`)}
              >
                View Full Details
              </button>
            )}
          </div>
        </div>
      </>
    );
  }

  // ── Render: Review & Confirm Extracted Fields ──────────────────
  if (step === "confirm") {
    return (
      <>
        <Navbar />
        <div className="page-wrapper">
          <button
            className="btn btn-ghost"
            onClick={() => setStep("upload")}
            style={{ marginBottom: "1rem" }}
          >
            <ArrowLeft size={16} /> Re-upload Document
          </button>

          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.5rem" }}>
            <h1 className="page-title">Review Extracted Synopsis Details</h1>
            <span className="badge badge-green" style={{ display: "flex", alignItems: "center", gap: "0.3rem" }}>
              <Sparkles size={14} /> AI Extracted
            </span>
          </div>
          <p className="page-subtitle">
            Our AI extracted the following sections from your PDF. You can edit any field before final submission.
          </p>

          <form onSubmit={handleFinalSubmit} className="card" style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            {/* 1. Project Title */}
            <div className="form-group">
              <label style={{ fontWeight: 600 }}>1. Project Title *</label>
              <input
                type="text"
                name="title"
                value={proposal.title}
                onChange={handleFieldChange}
                required
              />
            </div>

            {/* 2. Problem Statement */}
            <div className="form-group">
              <label style={{ fontWeight: 600 }}>2. Problem Statement (30% Similarity Weight) *</label>
              <textarea
                name="problem_stmt"
                rows={4}
                value={proposal.problem_stmt}
                onChange={handleFieldChange}
                required
              />
            </div>

            {/* 3. Proposed Solution */}
            <div className="form-group">
              <label style={{ fontWeight: 600 }}>3. Proposed Solution (25% Similarity Weight)</label>
              <textarea
                name="proposed_soln"
                rows={3}
                value={proposal.proposed_soln}
                onChange={handleFieldChange}
              />
            </div>

            {/* 4. Main Objectives */}
            <div className="form-group">
              <label style={{ fontWeight: 600 }}>4. Main Objectives (20% Similarity Weight)</label>
              <textarea
                name="objectives"
                rows={3}
                value={proposal.objectives}
                onChange={handleFieldChange}
                placeholder="1. First objective&#10;2. Second objective"
              />
            </div>

            {/* 5. Key Features & 6. Methodology */}
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
              <div className="form-group">
                <label style={{ fontWeight: 600 }}>5. Key Features (5% Similarity Weight)</label>
                <textarea
                  name="key_features"
                  rows={3}
                  value={proposal.key_features}
                  onChange={handleFieldChange}
                />
              </div>
              <div className="form-group">
                <label style={{ fontWeight: 600 }}>6. Methodology (10% Similarity Weight)</label>
                <textarea
                  name="methodology"
                  rows={3}
                  value={proposal.methodology}
                  onChange={handleFieldChange}
                />
              </div>
            </div>

            {/* 7. Technologies & 8. Keywords */}
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
              <div className="form-group">
                <label style={{ fontWeight: 600 }}>7. Technologies Used (5% Similarity Weight)</label>
                <input
                  type="text"
                  name="technologies"
                  value={proposal.technologies}
                  onChange={handleFieldChange}
                  placeholder="Python, React, FastAPI, Sentence-BERT, MySQL"
                />
              </div>
              <div className="form-group">
                <label style={{ fontWeight: 600 }}>8. Important Keywords (5% Similarity Weight)</label>
                <input
                  type="text"
                  name="keywords"
                  value={proposal.keywords}
                  onChange={handleFieldChange}
                  placeholder="NLP, Transformer, Semantic Search, Plagiarism"
                />
              </div>
            </div>

            {/* 9. Expected Outcome */}
            <div className="form-group">
              <label style={{ fontWeight: 600 }}>9. Expected Outcome</label>
              <textarea
                name="expected_outcomes"
                rows={2}
                value={proposal.expected_outcomes}
                onChange={handleFieldChange}
              />
            </div>

            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1rem" }}>
              <button
                type="button"
                className="btn btn-outline"
                onClick={() => setStep("upload")}
              >
                Cancel
              </button>
              <button type="submit" className="btn btn-primary" style={{ padding: "0.65rem 1.75rem" }}>
                <Send size={16} /> Confirm & Submit to Approval Queue
              </button>
            </div>
          </form>
        </div>
      </>
    );
  }

  // ── Render: Locked Screen if Approved ──────────────────────────
  if (hasApprovedProject) {
    return (
      <>
        <Navbar />
        <div className="page-wrapper" style={{ maxWidth: "680px", margin: "4rem auto", textAlign: "center" }}>
          <div className="card" style={{ padding: "3rem 2rem", borderTop: "4px solid var(--success)" }}>
            <div style={{ display: "inline-flex", padding: "1.2rem", borderRadius: "50%", background: "#f0fdf4", marginBottom: "1.2rem" }}>
              <Lock size={44} color="#16a34a" />
            </div>
            <h2 style={{ fontSize: "1.35rem", fontWeight: 700, marginBottom: "0.5rem" }}>
              Synopsis Upload Locked
            </h2>
            <p style={{ color: "var(--text-muted)", fontSize: "0.95rem", lineHeight: 1.6, maxWidth: "520px", margin: "0 auto 1.5rem" }}>
              You already have an approved project{approvedProjectTitle ? ` ("${approvedProjectTitle}")` : ""}.
              Under university academic regulations, once your project proposal is approved by faculty, further synopsis submissions are locked.
            </p>
            <div style={{ display: "flex", gap: "0.75rem", justifyContent: "center" }}>
              <button className="btn btn-primary" onClick={() => navigate("/student/dashboard")}>
                View My Dashboard
              </button>
            </div>
          </div>
        </div>
      </>
    );
  }

  // ── Render: Initial PDF Upload Screen ──────────────────────────
  return (
    <>
      <Navbar />
      <div className="page-wrapper">
        <h1 className="page-title">Submit Synopsis PDF</h1>
        <p className="page-subtitle">
          Upload your project synopsis in PDF format. Our AI extracts structured details automatically.
        </p>

        <div className="card" style={{ maxWidth: "680px", margin: "0 auto", padding: "2.5rem 2rem", textAlign: "center" }}>
          {/* Upload Dropzone */}
          <div
            style={{
              border: "2px dashed var(--primary)",
              borderRadius: "14px",
              padding: "2.5rem 1.5rem",
              background: "var(--bg)",
              cursor: "pointer",
              transition: "border-color 0.2s",
            }}
            onClick={() => document.getElementById("synopsis-file-input").click()}
          >
            <UploadCloud size={48} color="var(--primary)" style={{ margin: "0 auto 1rem" }} />
            <h3 style={{ fontSize: "1.1rem", fontWeight: 700, marginBottom: "0.4rem" }}>
              {file ? file.name : "Select or drag your synopsis PDF here"}
            </h3>
            <p style={{ color: "var(--text-muted)", fontSize: "0.85rem" }}>
              Supports standard and scanned PDF documents up to 15 MB
            </p>
            <input
              id="synopsis-file-input"
              type="file"
              accept=".pdf"
              onChange={handleFileSelect}
              style={{ display: "none" }}
            />
          </div>

          {/* Selected File Details */}
          {file && (
            <div style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              background: "#fff",
              border: "1px solid var(--border)",
              borderRadius: "8px",
              padding: "0.75rem 1rem",
              marginTop: "1.25rem",
              textAlign: "left",
            }}>
              <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                <FileText size={22} color="var(--primary)" />
                <div>
                  <p style={{ fontWeight: 600, fontSize: "0.9rem" }}>{file.name}</p>
                  <p style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                    {(file.size / (1024 * 1024)).toFixed(2)} MB
                  </p>
                </div>
              </div>
              <span className="badge badge-green">Ready to extract</span>
            </div>
          )}

          {/* Action button */}
          <button
            className="btn btn-primary"
            onClick={handleExtractPDF}
            disabled={!file}
            style={{ width: "100%", justifyContent: "center", padding: "0.75rem", marginTop: "1.5rem", fontSize: "0.95rem" }}
          >
            <Sparkles size={16} /> Upload & Extract Information
          </button>
        </div>
      </div>
    </>
  );
}

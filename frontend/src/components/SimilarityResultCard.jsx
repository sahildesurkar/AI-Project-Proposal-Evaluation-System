/**
 * components/SimilarityResultCard.jsx
 * ─────────────────────────────────────
 * Displays department-wide AI similarity analysis results with complete transparency:
 *   - Verdict banner (unique / similar / rejected_by_ai / insufficient_data)
 *   - Top similarity score + visual gradient bar
 *   - Clear distinction between "Approved Reference Project" and "Active Proposal Under Review"
 *   - Compared Project ID, Title, Department, Section
 *   - Section-wise similarity breakdown (8 sections with exact weights)
 *   - Plain-English matching aspects vs differing aspects
 *   - Explanation & suggestions (Gemini)
 *   - Full disclaimer & transparency metadata
 */

import { AlertTriangle, CheckCircle, XCircle, Info, Lightbulb, Building2, HelpCircle, FileText } from "lucide-react";

const verdictConfig = {
  unique: {
    icon: <CheckCircle size={22} color="var(--success)" />,
    bannerStyle: { background: "#f0fdf4", border: "1px solid #bbf7d0", color: "#15803d" },
    barClass: "score-bar-fill unique",
  },
  similar: {
    icon: <AlertTriangle size={22} color="var(--warning)" />,
    bannerStyle: { background: "#fffbeb", border: "1px solid #fde68a", color: "#92400e" },
    barClass: "score-bar-fill similar",
  },
  rejected_by_ai: {
    icon: <XCircle size={22} color="#dc2626" />,
    bannerStyle: { background: "#fef2f2", border: "2px solid #ef4444", color: "#991b1b" },
    barClass: "score-bar-fill very_similar",
  },
  insufficient_data: {
    icon: <HelpCircle size={22} color="#475569" />,
    bannerStyle: { background: "#f8fafc", border: "1px solid #cbd5e1", color: "#334155" },
    barClass: "score-bar-fill unique",
  },
};

export default function SimilarityResultCard({ result }) {
  if (!result) return null;

  const config = verdictConfig[result.verdict] || verdictConfig.unique;
  const scorePercent = parseFloat(result.top_score_percent) || 0;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
      {/* ── Verdict Banner ───────────────────────────────────────── */}
      <div style={{
        ...config.bannerStyle,
        borderRadius: "10px",
        padding: "1rem 1.25rem",
        display: "flex",
        alignItems: "center",
        gap: "0.75rem",
        fontWeight: 600,
        fontSize: "1rem",
      }}>
        {config.icon}
        <div>
          <span>{result.verdict_label}</span>
          <span style={{ display: "block", fontSize: "0.78rem", fontWeight: 400, marginTop: "2px" }}>
            Department Scope: <strong>{result.department_code || "Department-Wide"}</strong> (Evaluated against all sections • Database as Source of Truth)
          </span>
        </div>
      </div>

      {/* ── Top Score + Bar ──────────────────────────────────────── */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.5rem" }}>
          <span style={{ fontWeight: 600 }}>Highest Validated Semantic Similarity in Department</span>
          <span style={{ fontWeight: 700, fontSize: "1.2rem", color: scorePercent >= 60 ? "#dc2626" : scorePercent >= 40 ? "#d97706" : "#16a34a" }}>
            {result.top_score_percent}
          </span>
        </div>
        <div className="score-bar-bg">
          <div
            className={config.barClass}
            style={{ width: `${Math.min(scorePercent, 100)}%` }}
          />
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.78rem", color: "var(--text-muted)", marginTop: "0.6rem" }}>
          <span>Evaluation Rules: &lt; 60% = Eligible for Faculty Review Queue</span>
          <span>≥ 60% = Automatically Rejected by AI</span>
        </div>
      </div>

      {/* ── Candidate Comparison Transparency List ────────────────── */}
      {result.top_matches && result.top_matches.length > 0 ? (
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
            <h3 style={{ fontWeight: 700, fontSize: "1rem" }}>
              Compared Department Projects & Similarity Breakdown ({result.top_matches.length})
            </h3>
            <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
              Sorted by Semantic Score
            </span>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
            {result.top_matches.map((match, i) => {
              const pct = parseFloat(match.similarity_percent) || 0;
              const barClass =
                pct < 40 ? "unique" : pct < 60 ? "similar" : "very_similar";

              return (
                <div key={match.submission_id || i} style={{
                  borderLeft: `4px solid ${pct >= 60 ? "#ef4444" : pct >= 40 ? "#f59e0b" : "#10b981"}`,
                  paddingLeft: "1.1rem",
                  paddingBottom: "0.5rem",
                }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "0.5rem" }}>
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                        <span style={{ fontWeight: 700, fontSize: "0.98rem" }}>
                          #{i + 1} · {match.title}
                        </span>
                        <span className="badge badge-gray" style={{ fontSize: "0.72rem" }}>
                          ID: #{match.submission_id}
                        </span>
                        <span className={`badge ${match.compared_record_type === "Approved Project" ? "badge-green" : "badge-purple"}`} style={{ fontSize: "0.72rem" }}>
                          {match.compared_record_type || "Approved Project"}
                        </span>
                      </div>

                      {/* Department and Section Badge */}
                      <div style={{ display: "flex", gap: "0.4rem", marginTop: "0.3rem", alignItems: "center" }}>
                        <span className="badge badge-purple" style={{ fontSize: "0.72rem" }}>
                          <Building2 size={11} style={{ marginRight: "2px" }} />
                          {match.department_code || "CSE"} • {match.section_name || "Section"}
                        </span>
                        {match.academic_year && (
                          <span className="badge badge-gray" style={{ fontSize: "0.72rem" }}>
                            {match.academic_year}
                          </span>
                        )}
                      </div>
                    </div>

                    <span style={{
                      fontWeight: 700,
                      fontSize: "1.1rem",
                      color: pct >= 60 ? "#dc2626" : pct >= 40 ? "#d97706" : "#16a34a"
                    }}>
                      {match.similarity_percent}
                    </span>
                  </div>

                  <div className="score-bar-bg" style={{ marginTop: "0.5rem", height: "6px" }}>
                    <div
                      className={`score-bar-fill ${barClass}`}
                      style={{ width: `${Math.min(pct, 100)}%` }}
                    />
                  </div>

                  {/* Section Content Snippet */}
                  <div style={{ marginTop: "0.6rem", fontSize: "0.82rem", color: "var(--text)", lineHeight: 1.5 }}>
                    <p style={{ margin: "0.2rem 0" }}>
                      <strong>Problem Statement:</strong> {match.problem_stmt}
                    </p>
                    {match.proposed_soln && match.proposed_soln !== "Not specified in synopsis" && (
                      <p style={{ margin: "0.2rem 0", color: "var(--text-muted)" }}>
                        <strong>Proposed Solution:</strong> {match.proposed_soln}
                      </p>
                    )}
                  </div>

                  {/* Section-Wise Breakdown (8 Key Points) */}
                  {match.breakdown && (
                    <div style={{
                      marginTop: "0.65rem",
                      background: "#f8fafc",
                      border: "1px solid var(--border)",
                      borderRadius: "6px",
                      padding: "0.5rem 0.75rem",
                      fontSize: "0.75rem",
                    }}>
                      <span style={{ fontWeight: 600, display: "block", marginBottom: "0.3rem", color: "var(--text)" }}>
                        Section-Wise Semantic Score Breakdown:
                      </span>
                      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))", gap: "0.4rem" }}>
                        <div>
                          Problem Statement (25%):{" "}
                          <strong>
                            {match.breakdown.problem_stmt_score !== null && match.breakdown.problem_stmt_score !== undefined
                              ? `${(match.breakdown.problem_stmt_score * 100).toFixed(1)}%`
                              : "Not specified"}
                          </strong>
                        </div>
                        <div>
                          Proposed Solution (25%):{" "}
                          <strong>
                            {match.breakdown.proposed_soln_score !== null && match.breakdown.proposed_soln_score !== undefined
                              ? `${(match.breakdown.proposed_soln_score * 100).toFixed(1)}%`
                              : "Not specified"}
                          </strong>
                        </div>
                        <div>
                          Main Objectives (15%):{" "}
                          <strong>
                            {match.breakdown.objectives_score !== null && match.breakdown.objectives_score !== undefined
                              ? `${(match.breakdown.objectives_score * 100).toFixed(1)}%`
                              : "Not specified"}
                          </strong>
                        </div>
                        <div>
                          Key Features (15%):{" "}
                          <strong>
                            {match.breakdown.key_features_score !== null && match.breakdown.key_features_score !== undefined
                              ? `${(match.breakdown.key_features_score * 100).toFixed(1)}%`
                              : "Not specified"}
                          </strong>
                        </div>
                        <div>
                          Methodology (10%):{" "}
                          <strong>
                            {match.breakdown.methodology_score !== null && match.breakdown.methodology_score !== undefined
                              ? `${(match.breakdown.methodology_score * 100).toFixed(1)}%`
                              : "Not specified"}
                          </strong>
                        </div>
                        <div>
                          Expected Outcomes (5%):{" "}
                          <strong>
                            {match.breakdown.expected_outcomes_score !== null && match.breakdown.expected_outcomes_score !== undefined
                              ? `${(match.breakdown.expected_outcomes_score * 100).toFixed(1)}%`
                              : "Not specified"}
                          </strong>
                        </div>
                        <div>
                          Project Title (5%):{" "}
                          <strong>
                            {match.breakdown.title_score !== null && match.breakdown.title_score !== undefined
                              ? `${(match.breakdown.title_score * 100).toFixed(1)}%`
                              : "Not specified"}
                          </strong>
                        </div>
                        <div>
                          Technologies (Control):{" "}
                          <strong>
                            {match.breakdown.technologies_score !== null && match.breakdown.technologies_score !== undefined
                              ? `${(match.breakdown.technologies_score * 100).toFixed(1)}%`
                              : "Not specified"}
                          </strong>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Matching vs Differing Aspects */}
                  {(match.similar_aspects?.length > 0 || match.differing_aspects?.length > 0) && (
                    <div style={{ display: "flex", gap: "1rem", marginTop: "0.5rem", fontSize: "0.75rem", flexWrap: "wrap" }}>
                      {match.similar_aspects?.length > 0 && (
                        <div>
                          <span style={{ color: "#b91c1c", fontWeight: 600 }}>Similar Elements: </span>
                          <span style={{ color: "var(--text-muted)" }}>{match.similar_aspects.join(", ")}</span>
                        </div>
                      )}
                      {match.differing_aspects?.length > 0 && (
                        <div>
                          <span style={{ color: "#15803d", fontWeight: 600 }}>Distinct Differences: </span>
                          <span style={{ color: "var(--text-muted)" }}>{match.differing_aspects.join(", ")}</span>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="card" style={{ textAlign: "center", padding: "2rem", color: "var(--text-muted)" }}>
          <FileText size={32} style={{ margin: "0 auto 0.5rem", opacity: 0.5 }} />
          <h4 style={{ fontWeight: 600, fontSize: "0.95rem", color: "var(--text)" }}>
            No existing projects available for comparison.
          </h4>
          <p style={{ fontSize: "0.82rem", maxWidth: "420px", margin: "0.3rem auto 0" }}>
            This is the first project submission within this department. No prior approved projects or active proposals exist to compare against.
          </p>
        </div>
      )}

      {/* ── Gemini Explanation ───────────────────────────────────── */}
      {result.llm_explanation && (
        <div className="card" style={{ borderLeft: "4px solid var(--info)" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.6rem" }}>
            <Info size={16} color="var(--info)" />
            <span style={{ fontWeight: 700, fontSize: "0.9rem" }}>AI Explanation</span>
            <span className="badge badge-blue" style={{ fontSize: "0.68rem" }}>Gemini</span>
          </div>
          <p style={{ fontSize: "0.9rem", lineHeight: 1.7 }}>{result.llm_explanation}</p>
        </div>
      )}

      {/* ── Improvement Suggestions ──────────────────────────────── */}
      {result.suggestions && (
        <div className="card" style={{ borderLeft: "4px solid var(--warning)" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.6rem" }}>
            <Lightbulb size={16} color="var(--warning)" />
            <span style={{ fontWeight: 700, fontSize: "0.9rem" }}>Improvement Suggestions</span>
          </div>
          <pre style={{ fontFamily: "inherit", fontSize: "0.9rem", whiteSpace: "pre-wrap", lineHeight: 1.7 }}>
            {result.suggestions}
          </pre>
        </div>
      )}

      {/* ── Disclaimer ───────────────────────────────────────────── */}
      <div style={{
        background: "#f8fafc",
        border: "1px dashed var(--border)",
        borderRadius: "8px",
        padding: "0.75rem 1rem",
        fontSize: "0.78rem",
        color: "var(--text-muted)",
        lineHeight: 1.6,
      }}>
        ⚠️ <strong>Disclaimer:</strong> {result.disclaimer}
      </div>
    </div>
  );
}

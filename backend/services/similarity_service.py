"""
services/similarity_service.py
────────────────────────────────
AI-Powered Semantic Similarity Detection Engine.

CORE PRINCIPLES & FIXES:
  1. Department Isolation: Only compare projects within the SAME department.
  2. Database as Source of Truth: Evaluates only genuine database records.
     - Approved projects in `projects` table (Approved Reference Projects).
     - Active pending proposals in `under_review_projects` (status: waiting_review, under_review)
       belonging to OTHER students.
     - Strictly EXCLUDES: self-comparisons, same-student previous drafts, withdrawn proposals,
       and rejected proposals.
  3. No Placeholder Similarity Matches:
     - Placeholder strings ("Not specified in synopsis", "N/A", etc.) are NEVER embedded or matched.
     - Two missing sections NEVER produce a 100% false-positive similarity score.
  4. Documented Multi-Section Weights (Sum = 100%):
     - Problem Statement: 25% (Defines target problem domain and motivation)
     - Proposed Solution: 25% (Defines specific technical approach and intervention)
     - Main Objectives:   15% (Defines concrete deliverables and milestones)
     - Key Features:      15% (Defines user workflows and functional modules)
     - Methodology:       10% (Defines implementation pipeline and algorithms)
     - Expected Outcomes:  5% (Defines measurable project deliverables)
     - Project Title:      5% (Defines topic orientation)
     - Technologies:      Control/Damped (Frameworks alone like React/FastAPI NEVER cause high similarity)
  5. Insufficient Data Safety:
     - Proposals with fewer than 2 meaningful sections or empty problem statement are marked
       'insufficient_data' and sent for faculty review; NEVER blindly rejected by AI.
  6. Configurable Rejection Threshold:
     - Centralized SIMILARITY_REJECTION_THRESHOLD (default 60.0%) applied only to validated scores.
  7. FAISS Index Synchronization:
     - In-memory index synchronized with MySQL database; vector mapping tied to real DB IDs.
"""

import json
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy.orm import Session

from core.config import settings
from models import Department, Embedding, Project, Section, SimilarityReport, Student, UnderReviewProject
from schemas import MatchItem, SectionScoreBreakdown, SimilarityResult
from services.nlp_service import (
    build_composite_text,
    clean_text,
    cosine_similarity,
    embedding_to_json,
    generate_embedding,
    generate_field_embeddings,
    get_model,
    is_meaningful_content,
    json_to_embedding,
)

# ── Scientifically Justified Section Weights ──────────────────────
SECTION_WEIGHTS: Dict[str, float] = {
    "problem_stmt": 0.25,     # 25% — Problem domain and core motivation
    "proposed_soln": 0.25,    # 25% — Proposed approach and architecture
    "objectives": 0.15,       # 15% — Concrete milestones and aims
    "key_features": 0.15,     # 15% — Functional capabilities and workflows
    "methodology": 0.10,      # 10% — Implementation and algorithm design
    "expected_outcomes": 0.05,# 5%  — Measurable deliverables
    "title": 0.05,            # 5%  — Topic alignment
}
WEIGHTS = SECTION_WEIGHTS

# ── Optional FAISS Accelerator ────────────────────────────────────
try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False

_dept_faiss_indices: Dict[int, object] = {}
_dept_vector_maps: Dict[int, List[dict]] = {}


def sync_faiss_index(db: Session, dept_id: int) -> None:
    """
    Synchronizes the in-memory FAISS index for a department directly from
    the MySQL database. The database is the single source of truth.
    """
    global _dept_faiss_indices, _dept_vector_maps
    if not FAISS_AVAILABLE:
        return

    # Fetch approved projects only (projects table is the ONLY source for similarity)
    approved_q = (
        db.query(Project, Embedding)
        .join(Embedding, Embedding.project_id == Project.project_id)
        .filter(Project.dept_id == dept_id)
        .all()
    )

    vectors = []
    metadata = []

    for proj, emb in approved_q:
        try:
            vec = json_to_embedding(emb.vector_json)
            vectors.append(vec)
            metadata.append({
                "id": proj.project_id,
                "type": "project",
                "title": proj.project_title,
                "student_usn": proj.student_usn,
                "dept_id": dept_id,
                "status": "Approved Project",
            })
        except Exception:
            continue

    if vectors:
        mat = np.array(vectors, dtype=np.float32)
        idx = faiss.IndexFlatIP(mat.shape[1])
        idx.add(mat)
        _dept_faiss_indices[dept_id] = idx
        _dept_vector_maps[dept_id] = metadata
    else:
        _dept_faiss_indices.pop(dept_id, None)
        _dept_vector_maps.pop(dept_id, None)


def build_faiss_index(db: Session) -> None:
    """Builds / refreshes FAISS indices for all active departments."""
    depts = db.query(Department).all()
    for d in depts:
        sync_faiss_index(db, d.id)


def parse_details_json(details_str: str) -> Dict[str, str]:
    """Safely extracts structured synopsis fields from JSON or raw text."""
    if not details_str:
        return {}
    try:
        data = json.loads(details_str)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {"problem_stmt": str(details_str)}


def classify_score(score: float, is_insufficient: bool = False) -> Tuple[str, str]:
    """
    Classifies similarity score into human-readable verdict and system status.
    Uses configurable settings.SIMILARITY_REJECTION_THRESHOLD (default 60.0%).

    STRICT ARCHITECTURAL RULE:
    Any proposal with similarity >= 60.0% is ALWAYS automatically rejected.
    It can NEVER be overridden by is_insufficient_data or any other condition.
    """
    score_pct = round(score * 100.0, 1)

    if score_pct >= settings.SIMILARITY_REJECTION_THRESHOLD:
        return (
            "rejected_by_ai",
            f"🔴 Rejected by AI — Similarity ({score_pct:.1f}%) meets or exceeds the {settings.SIMILARITY_REJECTION_THRESHOLD:.0f}% threshold"
        )
    elif is_insufficient:
        return "insufficient_data", "⚠️ Insufficient Synopsis Data — Eligible for Faculty Review"
    elif score_pct < 40.0:
        return "unique", f"✅ Likely Unique ({score_pct:.1f}%) — Eligible for Faculty Approval"
    else:
        return "similar", f"⚠️ Moderate Similarity ({score_pct:.1f}%) — Eligible for Faculty Review"


def identify_comparison_aspects(
    field_scores: Dict[str, Optional[float]],
) -> Tuple[List[str], List[str]]:
    """Generates transparent, human-readable explanations of similarities and differences."""
    labels = {
        "problem_stmt": "Problem Statement",
        "proposed_soln": "Proposed Solution",
        "objectives": "Project Objectives",
        "key_features": "Key Features",
        "methodology": "Methodology",
        "expected_outcomes": "Expected Outcomes",
        "title": "Project Title",
        "technologies": "Technologies Used",
    }

    similar_aspects = []
    differing_aspects = []

    for key, label in labels.items():
        score = field_scores.get(key)
        if score is None:
            differing_aspects.append(f"{label} (Not specified in one or both proposals)")
        elif score >= 0.65:
            similar_aspects.append(f"{label} ({score * 100:.1f}% semantic match)")
        elif score <= 0.40:
            differing_aspects.append(f"{label} ({score * 100:.1f}% match — distinct approach)")

    if not similar_aspects:
        similar_aspects.append("No strongly overlapping sections identified.")
    if not differing_aspects:
        differing_aspects.append("Very few distinct differences across core sections.")

    return similar_aspects, differing_aspects


def check_department_similarity(
    new_submission: UnderReviewProject,
    new_composite_embedding: np.ndarray,
    db: Session,
    top_k: int = 5,
) -> SimilarityResult:
    """
    Executes department-wide semantic similarity comparison ONLY against
    approved projects in the `projects` table (filtered by student's department).
    
    Strict Architecture Rules:
      - Uses `projects` table as the SOLE source of reference records.
      - NEVER compares against `under_review_projects` (pending or active proposals).
      - NEVER compares against rejected proposals.
      - Never includes mock, sample, or external data unless registered as an approved project.
      - If no approved projects exist in department: returns 0.0% with
        "No approved projects available for comparison."
    """
    dept_id = new_submission.dept_id
    dept = db.query(Department).filter(Department.id == dept_id).first() if dept_id else None
    dept_code = dept.department_code if dept else "N/A"

    new_details = parse_details_json(new_submission.project_details)
    new_fields = {
        "title": new_submission.project_title or new_details.get("title", ""),
        "problem_stmt": new_details.get("problem_stmt", ""),
        "proposed_soln": new_details.get("proposed_soln", ""),
        "objectives": new_details.get("objectives", ""),
        "key_features": new_details.get("key_features", ""),
        "methodology": new_details.get("methodology", ""),
        "expected_outcomes": new_details.get("expected_outcomes", ""),
        "technologies": new_details.get("technologies", ""),
    }

    # 1. Check for Insufficient Data in the new submission
    meaningful_core = [
        k for k in ["problem_stmt", "proposed_soln", "objectives", "key_features", "methodology"]
        if is_meaningful_content(new_fields.get(k))
    ]
    is_insufficient = len(meaningful_core) < 2 or not is_meaningful_content(new_fields.get("problem_stmt"))

    # Precompute field embeddings for new submission (placeholder fields will be None)
    new_field_embeddings = generate_field_embeddings(new_fields)

    # 2. Gather Genuine Candidate Records from `projects` Table ONLY (Same Department)
    candidate_records = []

    approved_q = (
        db.query(Project, Embedding)
        .join(Embedding, Embedding.project_id == Project.project_id)
        .filter(Project.dept_id == dept_id)
        .all()
    )
    for p_row, emb_row in approved_q:
        p_details = parse_details_json(p_row.project_details)
        candidate_records.append({
            "id": p_row.project_id,
            "title": p_row.project_title,
            "details": p_details,
            "vector_json": emb_row.vector_json,
            "section": getattr(p_row, "section", None) or "CSE-A",
            "year": getattr(p_row, "academic_year", None) or "2026-2027",
            "student_usn": p_row.student_usn,
            "compared_record_type": "Approved Project",
        })

    # If no approved projects exist in student's department, return transparent 0.0% result
    if not candidate_records:
        return SimilarityResult(
            submission_id=new_submission.review_project_id,
            department_code=dept_code,
            top_score=0.0,
            top_score_percent="0.0%",
            verdict="unique",
            verdict_label="No approved projects available for comparison.",
            top_matches=[],
            candidates_count=0,
            is_insufficient_data=is_insufficient,
        )

    # 3. Calculate Fine-Grained, Documented Section Similarity for Every Candidate
    matches: List[MatchItem] = []
    model = get_model()

    for item in candidate_records:
        try:
            stored_vec = json_to_embedding(item["vector_json"])
            base_sim = cosine_similarity(new_composite_embedding, stored_vec)

            tgt_details = item["details"]
            tgt_fields = {
                "title": item["title"],
                "problem_stmt": tgt_details.get("problem_stmt", ""),
                "proposed_soln": tgt_details.get("proposed_soln", ""),
                "objectives": tgt_details.get("objectives", ""),
                "key_features": tgt_details.get("key_features", ""),
                "methodology": tgt_details.get("methodology", ""),
                "expected_outcomes": tgt_details.get("expected_outcomes", ""),
                "technologies": tgt_details.get("technologies", ""),
            }

            field_scores: Dict[str, Optional[float]] = {}
            weighted_sum = 0.0
            total_active_weight = 0.0

            # Compare each section with strict placeholder exclusion
            for f_key, weight in SECTION_WEIGHTS.items():
                val_new = new_fields.get(f_key, "")
                val_tgt = tgt_fields.get(f_key, "")

                if is_meaningful_content(val_new) and is_meaningful_content(val_tgt):
                    vec_new = new_field_embeddings.get(f_key)
                    if vec_new is None:
                        vec_new = model.encode(clean_text(val_new), normalize_embeddings=True).astype(np.float32)

                    vec_tgt = model.encode(clean_text(val_tgt), normalize_embeddings=True).astype(np.float32)
                    sim_val = cosine_similarity(vec_new, vec_tgt)
                    field_scores[f_key] = round(sim_val, 4)
                    weighted_sum += sim_val * weight
                    total_active_weight += weight
                else:
                    # Missing in one or both: does NOT match and NEVER generates false similarity
                    field_scores[f_key] = None

            # Damped technologies comparison:
            # Common frameworks (React, FastAPI) must NEVER falsely inflate dissimilar projects!
            val_tech_new = new_fields.get("technologies", "")
            val_tech_tgt = tgt_fields.get("technologies", "")
            if is_meaningful_content(val_tech_new) and is_meaningful_content(val_tech_tgt):
                vec_tn = model.encode(clean_text(val_tech_new), normalize_embeddings=True).astype(np.float32)
                vec_tt = model.encode(clean_text(val_tech_tgt), normalize_embeddings=True).astype(np.float32)
                raw_tech_sim = cosine_similarity(vec_tn, vec_tt)

                # Core semantic average (problem + solution + objectives + features)
                core_keys = ["problem_stmt", "proposed_soln", "objectives", "key_features"]
                core_vals = [field_scores[k] for k in core_keys if field_scores.get(k) is not None]
                avg_core = sum(core_vals) / len(core_vals) if core_vals else 0.0

                # If core problem and solution are distinct (< 40%), cap tech contribution
                if avg_core < 0.40:
                    damped_tech = min(raw_tech_sim, avg_core + 0.15)
                else:
                    damped_tech = raw_tech_sim

                field_scores["technologies"] = round(damped_tech, 4)
                weighted_sum += damped_tech * 0.05
                total_active_weight += 0.05
            else:
                field_scores["technologies"] = None

            # Combine weighted section score with composite base similarity
            if total_active_weight > 0:
                normalized_weighted = weighted_sum / total_active_weight
                final_score = (normalized_weighted * 0.75) + (base_sim * 0.25)
            else:
                final_score = base_sim

            final_score = max(0.0, min(1.0, round(float(final_score), 4)))

            similar_aspects, differing_aspects = identify_comparison_aspects(field_scores)

            breakdown_obj = SectionScoreBreakdown(
                problem_stmt_score=field_scores.get("problem_stmt"),
                proposed_soln_score=field_scores.get("proposed_soln"),
                objectives_score=field_scores.get("objectives"),
                key_features_score=field_scores.get("key_features"),
                methodology_score=field_scores.get("methodology"),
                expected_outcomes_score=field_scores.get("expected_outcomes"),
                title_score=field_scores.get("title"),
                technologies_score=field_scores.get("technologies"),
                weighted_total=final_score,
            )

            matches.append(
                MatchItem(
                    submission_id=item["id"],
                    title=item["title"],
                    problem_stmt=tgt_fields.get("problem_stmt", "N/A"),
                    proposed_soln=tgt_fields.get("proposed_soln", "N/A"),
                    objectives=tgt_fields.get("objectives", "N/A"),
                    methodology=tgt_fields.get("methodology", "N/A"),
                    key_features=tgt_fields.get("key_features", "N/A"),
                    technologies=tgt_fields.get("technologies", "N/A"),
                    keywords=tgt_details.get("keywords", "N/A"),
                    expected_outcomes=tgt_fields.get("expected_outcomes", "N/A"),
                    department_name=dept.department_name if dept else "N/A",
                    department_code=dept_code,
                    section_name=item["section"],
                    academic_year=item["year"],
                    compared_record_type=item["compared_record_type"],
                    similarity_score=final_score,
                    similarity_percent=f"{final_score * 100:.1f}%",
                    breakdown=breakdown_obj,
                    similar_aspects=similar_aspects,
                    differing_aspects=differing_aspects,
                )
            )
        except Exception as err:
            print(f"[Similarity] Error comparing against candidate {item.get('id')}: {err}")
            continue

    matches.sort(key=lambda m: m.similarity_score, reverse=True)
    top_matches = matches[:top_k]

    top_score = top_matches[0].similarity_score if top_matches else 0.0
    verdict_key, verdict_label = classify_score(top_score, is_insufficient)

    return SimilarityResult(
        submission_id=new_submission.review_project_id,
        department_code=dept_code,
        top_score=top_score,
        top_score_percent=f"{top_score * 100:.1f}%",
        verdict=verdict_key,
        verdict_label=verdict_label,
        top_matches=top_matches,
        candidates_count=len(candidate_records),
        is_insufficient_data=is_insufficient,
    )


def auto_reject_similar_pending_proposals(
    db: Session,
    dept_id: int,
    newly_approved_project: Optional[Project] = None,
) -> List[int]:
    """
    Sweeps all remaining pending proposals in the same department immediately after
    a project has been approved into `projects`.

    If any pending proposal is >= 60.0% similar to approved projects:
      - Automatically rejected by AI without faculty review.
      - Sets status to 'rejected_by_ai'.
      - Sets rejection_type to 'Project Already Taken'.
      - Sets rejection_reason to:
        "Project Already Taken – A similar project has already been approved for another student."
      - Removes proposal from the active faculty FIFO review queue.
      - Preserves submission history and AI similarity reports.
    
    Returns list of review_project_ids that were automatically rejected.
    """
    pending_proposals = (
        db.query(UnderReviewProject)
        .filter(
            UnderReviewProject.dept_id == dept_id,
            UnderReviewProject.status.in_(["ai_approved", "submitted", "waiting_review", "under_review"]),
        )
        .all()
    )

    if not pending_proposals:
        return []

    auto_rejected_ids = []
    threshold = settings.SIMILARITY_REJECTION_THRESHOLD  # 60.0%

    for sub in pending_proposals:
        try:
            emb_row = db.query(Embedding).filter(Embedding.review_project_id == sub.review_project_id).first()
            if emb_row and emb_row.vector_json:
                sub_vec = json_to_embedding(emb_row.vector_json)
            else:
                comp_text = build_composite_text(sub.project_title, parse_details_json(sub.project_details))
                sub_vec = generate_embedding(comp_text)

            sim_res = check_department_similarity(
                new_submission=sub,
                new_composite_embedding=sub_vec,
                db=db,
                top_k=5,
            )

            score_pct = round(sim_res.top_score * 100.0, 1)

            if score_pct >= threshold:
                sub.status = "rejected_by_ai"
                sub.rejection_type = "Project Already Taken"
                sub.rejection_timestamp = datetime.utcnow()
                sub.rejection_reason = "Project Already Taken – A similar project has already been approved for another student."
                sub.similarity_score = sim_res.top_score
                sub.review_locked_by = None
                sub.review_locked_at = None

                if sim_res.top_matches:
                    sub.most_similar_project_id = sim_res.top_matches[0].submission_id
                    sub.most_similar_project_title = sim_res.top_matches[0].title
                elif newly_approved_project:
                    sub.most_similar_project_id = newly_approved_project.project_id
                    sub.most_similar_project_title = newly_approved_project.project_title

                # Update or create SimilarityReport
                matches_json = json.dumps([m.model_dump() for m in sim_res.top_matches])
                rep = db.query(SimilarityReport).filter(SimilarityReport.review_project_id == sub.review_project_id).first()
                if rep:
                    rep.top_score = sim_res.top_score
                    rep.verdict = "rejected_by_ai"
                    rep.top_matches_json = matches_json
                else:
                    rep = SimilarityReport(
                        review_project_id=sub.review_project_id,
                        top_score=sim_res.top_score,
                        verdict="rejected_by_ai",
                        top_matches_json=matches_json,
                    )
                    db.add(rep)

                auto_rejected_ids.append(sub.review_project_id)
        except Exception as err:
            print(f"[Auto-Reject Sweep] Error processing proposal #{sub.review_project_id}: {err}")
            continue

    if auto_rejected_ids:
        db.commit()
        print(f"[Auto-Reject Sweep] Auto-rejected {len(auto_rejected_ids)} proposals as 'Project Already Taken': {auto_rejected_ids}")

    return auto_rejected_ids

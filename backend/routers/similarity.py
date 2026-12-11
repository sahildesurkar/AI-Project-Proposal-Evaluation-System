"""
routers/similarity.py
──────────────────────
AI Similarity checking endpoint:
  POST /similarity/check/{submission_id}
    → Run department-wide semantic similarity check and store report for under_review_projects.
"""

import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from core.config import settings
from core.dependencies import get_current_user
from database import get_db
from models import Embedding, SimilarityReport, Student, UnderReviewProject
from schemas import SimilarityResult
from services import gemini_service
from services.nlp_service import (
    build_composite_text,
    embedding_to_json,
    generate_embedding,
)
from services.similarity_service import check_department_similarity, parse_details_json

router = APIRouter(prefix="/similarity", tags=["Similarity Check"])


@router.post("/check/{submission_id}", response_model=SimilarityResult)
def run_similarity_check(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
):
    """
    Runs the department-wide semantic similarity check for a proposal in under_review_projects.
    """
    sub = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Proposal not found in under_review_projects.")

    if current_user.role == "student":
        student = db.query(Student).filter((Student.usn == current_user.usn) | (Student.email == current_user.email)).first()
        if not student or student.usn != sub.student_usn:
            raise HTTPException(status_code=403, detail="Access denied.")

    details = parse_details_json(sub.project_details)

    # 1. Build rich composite text and generate embedding
    composite_text = build_composite_text(
        title=sub.project_title,
        problem_stmt=details.get("problem_stmt", ""),
        objectives=details.get("objectives", ""),
        proposed_soln=details.get("proposed_soln", ""),
        methodology=details.get("methodology", ""),
        technologies=details.get("technologies", ""),
        key_features=details.get("key_features", ""),
        expected_outcomes=details.get("expected_outcomes", ""),
    )
    new_embedding = generate_embedding(composite_text)

    # 2. Update/Save embedding
    db.query(Embedding).filter(Embedding.review_project_id == submission_id).delete()
    emb_row = Embedding(
        review_project_id=submission_id,
        vector_json=embedding_to_json(new_embedding),
    )
    db.add(emb_row)
    db.commit()

    # 3. Department-Wide Similarity Check
    result = check_department_similarity(
        new_submission=sub,
        new_composite_embedding=new_embedding,
        db=db,
        top_k=5,
    )

    # 4. Gemini explanation (optional)
    llm_explanation = None
    suggestions = None

    if result.top_matches and result.top_score >= 0.50:
        best_match = result.top_matches[0]
        llm_explanation = gemini_service.explain_similarity(
            new_title=sub.project_title,
            new_problem=details.get("problem_stmt", ""),
            matched_title=best_match.title,
            matched_problem=best_match.problem_stmt,
            score_percent=result.top_score_percent,
        )
        suggestions = gemini_service.suggest_improvements(
            title=sub.project_title,
            problem=details.get("problem_stmt", ""),
            matched_title=best_match.title,
            matched_problem=best_match.problem_stmt,
        )

    result.llm_explanation = llm_explanation
    result.suggestions = suggestions

    # 5. Save report to DB
    db.query(SimilarityReport).filter(
        SimilarityReport.review_project_id == submission_id
    ).delete()

    report_row = SimilarityReport(
        review_project_id=submission_id,
        top_score=result.top_score,
        top_matches_json=json.dumps([m.model_dump() for m in result.top_matches]),
        llm_explanation=llm_explanation,
        suggestions=suggestions,
        verdict=result.verdict,
    )
    db.add(report_row)

    # 6. Apply Centralized 60.0% Similarity Rejection Threshold Rule
    score_pct = round(result.top_score * 100.0, 4)
    threshold = settings.SIMILARITY_REJECTION_THRESHOLD

    if score_pct >= threshold:
        sub.status = "rejected_by_ai"
        sub.rejection_type = "AI Automatic Rejection"
        sub.rejection_timestamp = datetime.utcnow()
        sub.rejection_reason = (
            f"Your project has been automatically rejected because its similarity score is {score_pct:.1f}%, "
            f"which meets or exceeds the allowed {threshold:.0f}% threshold. "
            "Please review the similarity report and submit a substantially different project proposal."
        )
        if result.top_matches:
            sub.most_similar_project_id = result.top_matches[0].submission_id
            sub.most_similar_project_title = result.top_matches[0].title
    elif sub.status == "rejected_by_ai" and score_pct < threshold:
        sub.status = "waiting_review"
        sub.rejection_reason = None
        sub.rejection_type = None
        sub.rejection_timestamp = None

    db.commit()

    return result

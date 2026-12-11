"""
routers/submissions.py
───────────────────────
Endpoints for student project proposal submissions:
  POST /submissions/extract-synopsis  → Upload PDF, extract 9 structured key points (Gemini AI / OCR)
  POST /submissions/submit-synopsis   → Save into `under_review_projects`, execute AI similarity & FIFO queue
  POST /submissions/                  → Direct submission
  GET  /submissions/                  → List authenticated student's proposals (under_review & approved)
  GET  /submissions/{id}              → Get proposal details, 9 key points, and similarity report
  GET  /submissions/download-pdf/{id} → Secure download/view of uploaded synopsis PDF
  DELETE /submissions/{id}            → Withdraw pending submission
"""

import json
import os
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from core.config import settings
from core.dependencies import get_current_user, get_current_user_flexible, require_student
from database import get_db
from models import (
    Department,
    Embedding,
    Faculty,
    FacultyReview,
    Project,
    Section,
    SimilarityReport,
    Student,
    UnderReviewProject,
)
from schemas import (
    ExtractedSynopsis,
    MessageResponse,
    SubmissionCreate,
    SubmissionOut,
)
from services import gemini_service, pdf_service
from services.nlp_service import (
    build_composite_text,
    embedding_to_json,
    generate_embedding,
)
from services.similarity_service import check_department_similarity, parse_details_json

router = APIRouter(prefix="/submissions", tags=["Submissions"])


def get_fifo_queue_position(submission: UnderReviewProject, db: Session) -> Optional[int]:
    """
    Computes real-time FIFO queue position for a proposal in under_review_projects within its department.
    Queue applies strictly to AI-approved proposals with similarity < 60%.
    Ordered strictly by submission_date ASC, review_project_id ASC.
    """
    # Guard: Submissions rejected by AI (similarity >= 60%) must NEVER receive a queue position
    if submission.status == "rejected_by_ai":
        return None
    if submission.similarity_score is not None and round(submission.similarity_score * 100.0, 1) >= settings.SIMILARITY_REJECTION_THRESHOLD:
        return None
    if submission.status not in ("ai_approved", "waiting_review", "under_review"):
        return None

    count_ahead = (
        db.query(UnderReviewProject)
        .filter(
            UnderReviewProject.dept_id == submission.dept_id,
            UnderReviewProject.status.in_(["ai_approved", "waiting_review", "under_review"]),
            (UnderReviewProject.similarity_score == None) | (UnderReviewProject.similarity_score < (settings.SIMILARITY_REJECTION_THRESHOLD / 100.0)),
            (
                (UnderReviewProject.submission_date < submission.submission_date)
                | (
                    (UnderReviewProject.submission_date == submission.submission_date)
                    & (UnderReviewProject.review_project_id < submission.review_project_id)
                )
            ),
        )
        .count()
    )
    return count_ahead + 1


def format_under_review_response(sub: UnderReviewProject, db: Session) -> SubmissionOut:
    """Populates SubmissionOut schema from UnderReviewProject record with 9 key points."""
    dept = sub.department
    stu = sub.student
    details = parse_details_json(sub.project_details)

    locked_by_name = None
    if sub.locked_faculty:
        locked_by_name = sub.locked_faculty.name

    report = sub.report
    top_score_pct = f"{report.top_score * 100:.1f}%" if report and report.top_score is not None else None

    return SubmissionOut(
        id=sub.review_project_id,
        user_id=stu.student_id if stu else 0,
        student_name=stu.name if stu else "Unknown",
        student_usn=sub.student_usn,
        department_id=sub.dept_id,
        department_name=dept.department_name if dept else "N/A",
        department_code=dept.department_code if dept else "CSE",
        section_id=None,
        section_name=sub.section or "CSE-A",
        academic_year=sub.academic_year or "2026-2027",
        semester=sub.semester or "5",
        title=sub.project_title,
        problem_stmt=details.get("problem_stmt", ""),
        proposed_soln=details.get("proposed_soln", "Not specified in synopsis"),
        objectives=details.get("objectives", "Not specified in synopsis"),
        key_features=details.get("key_features", "Not specified in synopsis"),
        methodology=details.get("methodology", "Not specified in synopsis"),
        technologies=details.get("technologies", "Not specified in synopsis"),
        expected_outcomes=details.get("expected_outcomes", "Not specified in synopsis"),
        keywords=details.get("keywords", "General Computer Science"),
        synopsis_pdf_path=sub.synopsis_pdf_path,
        status=sub.status,
        queue_position=get_fifo_queue_position(sub, db),
        review_locked_by=sub.review_locked_by,
        review_locked_by_name=locked_by_name,
        withdrawal_reason=sub.withdrawal_reason,
        rejection_reason=sub.rejection_reason,
        rejection_type=sub.rejection_type,
        rejection_timestamp=sub.rejection_timestamp,
        most_similar_project_id=sub.most_similar_project_id,
        most_similar_project_title=sub.most_similar_project_title,
        submitted_at=sub.submission_date,
        top_score_percent=top_score_pct,
    )


def format_approved_project_response(proj: Project, db: Session) -> SubmissionOut:
    """Populates SubmissionOut schema from approved Project record with 9 key points."""
    dept = proj.department
    stu = db.query(Student).filter(Student.usn == proj.student_usn).first()
    details = parse_details_json(proj.project_details)

    report = proj.report
    top_score_pct = f"{report.top_score * 100:.1f}%" if report and report.top_score is not None else None

    return SubmissionOut(
        id=proj.project_id,
        user_id=stu.student_id if stu else 0,
        student_name=stu.name if stu else "Unknown",
        student_usn=proj.student_usn,
        department_id=proj.dept_id,
        department_name=dept.department_name if dept else "N/A",
        department_code=dept.department_code if dept else "CSE",
        section_id=None,
        section_name=proj.section or "CSE-A",
        academic_year=proj.academic_year or "2026-2027",
        semester=proj.semester or "5",
        title=proj.project_title,
        problem_stmt=details.get("problem_stmt", ""),
        proposed_soln=details.get("proposed_soln", "Not specified in synopsis"),
        objectives=details.get("objectives", "Not specified in synopsis"),
        key_features=details.get("key_features", "Not specified in synopsis"),
        methodology=details.get("methodology", "Not specified in synopsis"),
        technologies=details.get("technologies", "Not specified in synopsis"),
        expected_outcomes=details.get("expected_outcomes", "Not specified in synopsis"),
        keywords=details.get("keywords", "General Computer Science"),
        synopsis_pdf_path=proj.synopsis_pdf_path,
        status="approved",
        queue_position=None,
        review_locked_by=None,
        review_locked_by_name=None,
        withdrawal_reason=None,
        rejection_reason=None,
        rejection_type=None,
        rejection_timestamp=None,
        most_similar_project_id=None,
        most_similar_project_title=None,
        submitted_at=proj.approval_date,
        top_score_percent=top_score_pct,
    )


def format_submission_response(record, db: Session) -> SubmissionOut:
    """Universal formatter accepting either Project or UnderReviewProject."""
    if isinstance(record, Project):
        return format_approved_project_response(record, db)
    return format_under_review_response(record, db)


@router.post("/extract-synopsis", response_model=ExtractedSynopsis)
async def extract_synopsis_pdf(
    file: UploadFile = File(...),
    current_student: Student = Depends(require_student),
):
    """
    Step 1: Upload synopsis PDF, extract 9 structured key points using Gemini AI / PyMuPDF OCR.
    Displays extracted key points to the student for verification and manual correction.
    Locked if student already has an approved project.
    """
    if current_student.project_id is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You already have an approved project. Uploading new synopsis files is locked.",
        )

    extracted = await pdf_service.process_synopsis_pdf(file)
    return extracted


@router.post("/submit-synopsis", response_model=SubmissionOut, status_code=status.HTTP_201_CREATED)
def submit_synopsis_project(
    data: SubmissionCreate,
    db: Session = Depends(get_db),
    current_student: Student = Depends(require_student),
):
    """
    Step 2: Submit verified project proposal.
      - Enforces rule: Once a student has an approved project (Student.project_id is NOT NULL),
        block any further project submissions.
      - Stores confirmed 9 structured key points in `under_review_projects.project_details`.
      - Runs department-wide AI similarity check against all approved projects in `projects`.
      - Applies Centralized 60.0% Rejection Threshold:
          * If similarity >= 60.0% -> auto-rejected by AI (never enters faculty FIFO queue).
          * If similarity < 60.0%  -> marked 'waiting_review' in FIFO faculty queue.
    """
    # 1. Block if student already has an approved project
    if current_student.project_id is not None:
        approved = db.query(Project).filter(Project.project_id == current_student.project_id).first()
        approved_title = approved.project_title if approved else f"#{current_student.project_id}"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"You already have an approved project ('{approved_title}'). Further submissions are prohibited.",
        )

    # 2. Package all 9 key points into consistent structured JSON
    structured_details = {
        "title": data.title.strip(),
        "problem_stmt": data.problem_stmt.strip(),
        "proposed_soln": (data.proposed_soln or "Not specified in synopsis").strip(),
        "objectives": (data.objectives or "Not specified in synopsis").strip(),
        "key_features": (data.key_features or "Not specified in synopsis").strip(),
        "methodology": (data.methodology or "Not specified in synopsis").strip(),
        "technologies": (data.technologies or "Not specified in synopsis").strip(),
        "expected_outcomes": (data.expected_outcomes or "Not specified in synopsis").strip(),
        "keywords": (data.keywords or "General Computer Science").strip(),
    }
    details_json = json.dumps(structured_details)

    # 3. Insert proposal into `under_review_projects`
    new_sub = UnderReviewProject(
        student_usn=current_student.usn,
        project_title=data.title.strip(),
        project_details=details_json,
        dept_id=current_student.dept_id,
        section=current_student.section,
        academic_year=current_student.academic_year,
        semester=current_student.semester,
        synopsis_pdf_path=data.synopsis_pdf_path,
        status="waiting_review",
        submission_date=datetime.utcnow(),
    )
    db.add(new_sub)
    db.commit()
    db.refresh(new_sub)

    # 4. Generate Sentence-BERT embedding from composite structured text
    composite_text = build_composite_text(
        title=new_sub.project_title,
        problem_stmt=structured_details["problem_stmt"],
        objectives=structured_details["objectives"],
        proposed_soln=structured_details["proposed_soln"],
        methodology=structured_details["methodology"],
        technologies=structured_details["technologies"],
        key_features=structured_details["key_features"],
        expected_outcomes=structured_details["expected_outcomes"],
    )
    emb_vector = generate_embedding(composite_text)

    emb_row = Embedding(
        review_project_id=new_sub.review_project_id,
        vector_json=embedding_to_json(emb_vector),
        model_used="all-MiniLM-L6-v2",
    )
    db.add(emb_row)
    db.commit()

    # 5. Execute Department-Wide Semantic Similarity Check
    sim_result = check_department_similarity(
        new_submission=new_sub,
        new_composite_embedding=emb_vector,
        db=db,
        top_k=5,
    )

    new_sub.similarity_score = sim_result.top_score

    # 6. Optional Gemini explanation if similarity >= 50%
    llm_explanation = None
    suggestions = None
    if sim_result.top_matches and sim_result.top_score >= 0.50:
        best_match = sim_result.top_matches[0]
        llm_explanation = gemini_service.explain_similarity(
            new_title=new_sub.project_title,
            new_problem=structured_details["problem_stmt"],
            matched_title=best_match.title,
            matched_problem=best_match.problem_stmt,
            score_percent=sim_result.top_score_percent,
        )
        suggestions = gemini_service.suggest_improvements(
            title=new_sub.project_title,
            problem=structured_details["problem_stmt"],
            matched_title=best_match.title,
            matched_problem=best_match.problem_stmt,
        )

    # 7. Store SimilarityReport in DB
    report_row = SimilarityReport(
        review_project_id=new_sub.review_project_id,
        top_score=sim_result.top_score,
        top_matches_json=json.dumps([m.model_dump() for m in sim_result.top_matches]),
        llm_explanation=llm_explanation,
        suggestions=suggestions,
        verdict=sim_result.verdict,
    )
    db.add(report_row)

    # 8. Apply Strict Centralized 60.0% Rejection Threshold Rule
    score_pct = round(sim_result.top_score * 100.0, 4)
    threshold = settings.SIMILARITY_REJECTION_THRESHOLD

    if score_pct >= threshold:
        # STRICT RULE: Similarity >= 60.0% is ALWAYS automatically rejected by AI.
        # It must NEVER enter the faculty queue.
        new_sub.status = "rejected_by_ai"
        new_sub.rejection_type = "AI Automatic Rejection"
        new_sub.rejection_timestamp = datetime.utcnow()
        new_sub.rejection_reason = (
            f"Your project has been automatically rejected because its similarity score is {score_pct:.1f}%, "
            f"which meets or exceeds the allowed {threshold:.0f}% threshold. "
            "Please review the similarity report and submit a substantially different project proposal."
        )
        if sim_result.top_matches:
            new_sub.most_similar_project_id = sim_result.top_matches[0].submission_id
            new_sub.most_similar_project_title = sim_result.top_matches[0].title
    else:
        # Similarity < 60.0%: Mark as AI Approved and forward to the faculty FIFO queue
        new_sub.status = "ai_approved"

    db.commit()
    db.refresh(new_sub)

    return format_under_review_response(new_sub, db)


@router.post("/", response_model=SubmissionOut, status_code=status.HTTP_201_CREATED)
def submit_direct_text_project(
    data: SubmissionCreate,
    db: Session = Depends(get_db),
    current_student: Student = Depends(require_student),
):
    """Direct submission fallback."""
    return submit_synopsis_project(data, db, current_student)


@router.get("/", response_model=List[SubmissionOut])
def list_student_submissions(
    db: Session = Depends(get_db),
    current_student: Student = Depends(require_student),
):
    """
    Returns all proposals for the authenticated student:
      - Active, waiting, under review, and rejected proposals from `under_review_projects`.
      - Approved project from `projects` table (if student has one).
    """
    results: List[SubmissionOut] = []

    # 1. Approved project
    if current_student.project_id:
        approved = db.query(Project).filter(Project.project_id == current_student.project_id).first()
        if approved:
            results.append(format_approved_project_response(approved, db))

    # 2. Under review proposals
    proposals = (
        db.query(UnderReviewProject)
        .filter(UnderReviewProject.student_usn == current_student.usn)
        .order_by(UnderReviewProject.submission_date.desc())
        .all()
    )
    for p in proposals:
        results.append(format_under_review_response(p, db))

    return results


@router.get("/{submission_id}")
def get_submission_detail(
    submission_id: int,
    db: Session = Depends(get_db),
    current_student: Student = Depends(require_student),
):
    """
    Full proposal detail, 9 structured key points, PDF path, and similarity report.
    Checks under_review_projects first, then projects table.
    """
    sub = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == submission_id).first()
    if sub:
        if sub.student_usn != current_student.usn:
            raise HTTPException(status_code=403, detail="Access denied.")

        report = sub.report
        review = db.query(FacultyReview).filter(FacultyReview.review_project_id == sub.review_project_id).first()

        matches = []
        if report and report.top_matches_json:
            try:
                matches = json.loads(report.top_matches_json)
            except Exception:
                matches = []

        sub_out = format_under_review_response(sub, db)
        return {
            "submission": sub_out.model_dump(),
            "similarity_report": {
                "top_score": report.top_score if report else None,
                "top_score_percent": f"{report.top_score * 100:.1f}%" if report and report.top_score is not None else None,
                "verdict": report.verdict if report else None,
                "top_matches": matches,
                "llm_explanation": report.llm_explanation if report else None,
                "suggestions": report.suggestions if report else None,
            } if report else None,
            "review": {
                "decision": review.decision if review else None,
                "comments": review.comments if review else None,
                "reviewed_at": review.reviewed_at if review else None,
                "faculty_name": review.faculty.name if review and review.faculty else None,
            } if review else None,
        }

    # Check approved projects table
    proj = db.query(Project).filter(Project.project_id == submission_id).first()
    if proj:
        if proj.student_usn != current_student.usn:
            raise HTTPException(status_code=403, detail="Access denied.")

        report = proj.report
        review = db.query(FacultyReview).filter(FacultyReview.project_id == proj.project_id).first()

        matches = []
        if report and report.top_matches_json:
            try:
                matches = json.loads(report.top_matches_json)
            except Exception:
                matches = []

        sub_out = format_approved_project_response(proj, db)
        return {
            "submission": sub_out.model_dump(),
            "similarity_report": {
                "top_score": report.top_score if report else None,
                "top_score_percent": f"{report.top_score * 100:.1f}%" if report and report.top_score is not None else None,
                "verdict": report.verdict if report else None,
                "top_matches": matches,
                "llm_explanation": report.llm_explanation if report else None,
                "suggestions": report.suggestions if report else None,
            } if report else None,
            "review": {
                "decision": review.decision if review else "approved",
                "comments": review.comments if review else "Approved project proposal.",
                "reviewed_at": review.reviewed_at if review else proj.approval_date,
                "faculty_name": review.faculty.name if review and review.faculty else None,
            } if review else None,
        }

    raise HTTPException(status_code=404, detail="Proposal not found.")


@router.get("/download-pdf/{submission_id}")
def download_synopsis_pdf(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user_flexible),
):
    """
    Download or view uploaded synopsis PDF for this proposal.
    Accessible to authorized Students (own submission), Faculty, and HODs.
    Accepts authentication via Authorization header or ?token=<jwt> query parameter.
    """
    sub = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == submission_id).first()
    proj = None
    if not sub:
        proj = db.query(Project).filter(Project.project_id == submission_id).first()

    if not sub and not proj:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    dept_id = sub.dept_id if sub else proj.dept_id
    student_usn = sub.student_usn if sub else proj.student_usn

    # RBAC Access Validation
    if current_user.role == "student":
        # Students can access proposals they submitted, or approved projects in their department
        if student_usn != current_user.usn and dept_id != current_user.dept_id:
            raise HTTPException(status_code=403, detail="Access denied to view this synopsis document.")
    elif current_user.role == "faculty":
        # Faculty must belong to the proposal's department
        if current_user.dept_id != dept_id:
            raise HTTPException(status_code=403, detail="Access denied: proposal belongs to another department.")
    elif current_user.role == "hod":
        # HOD must belong to the proposal's department
        if current_user.dept_id != dept_id:
            raise HTTPException(status_code=403, detail="Access denied: proposal belongs to another department.")

    pdf_path = sub.synopsis_pdf_path if sub else proj.synopsis_pdf_path
    if not pdf_path:
        raise HTTPException(status_code=404, detail="No synopsis PDF document was uploaded with this proposal.")

    # Robust file path resolution across working directories and operating systems
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    workspace_dir = os.path.dirname(backend_dir)
    filename = os.path.basename(pdf_path)

    candidate_paths = [
        pdf_path,
        os.path.abspath(pdf_path),
        os.path.join(backend_dir, pdf_path),
        os.path.join(workspace_dir, pdf_path),
        os.path.join(backend_dir, "uploads", "synopsis", filename),
        os.path.join(workspace_dir, "uploads", "synopsis", filename),
    ]

    resolved_path = None
    for cp in candidate_paths:
        if cp and os.path.isfile(cp):
            resolved_path = cp
            break

    if not resolved_path:
        raise HTTPException(
            status_code=404,
            detail=f"Synopsis PDF file '{filename}' was not found on server storage.",
        )

    return FileResponse(
        path=resolved_path,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.delete("/{submission_id}", response_model=MessageResponse)
def withdraw_submission(
    submission_id: int,
    db: Session = Depends(get_db),
    current_student: Student = Depends(require_student),
):
    """Allows student to withdraw a proposal while still in waiting_review status."""
    sub = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    if sub.student_usn != current_student.usn:
        raise HTTPException(status_code=403, detail="Access denied.")

    if sub.status in ("approved", "under_review"):
        raise HTTPException(
            status_code=400,
            detail="Cannot withdraw a proposal that is currently under faculty review or approved.",
        )

    sub.status = "withdrawn"
    sub.withdrawal_reason = "Withdrawn by student."
    db.commit()

    return {"message": "Proposal successfully withdrawn."}

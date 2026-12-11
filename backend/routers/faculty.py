"""
routers/faculty.py
───────────────────
Department-aware Faculty Dashboard with FIFO Queue Processing:
  GET  /faculty/submissions          → List FIFO queue and reviewed submissions with filters
  GET  /faculty/submissions/{id}     → View proposal, 9 structured key points, and similarity report
  POST /faculty/lock/{id}            → Lock submission for concurrent review prevention
  POST /faculty/unlock/{id}          → Release review lock
  POST /faculty/review/{id}          → Approve (atomic transition to `projects`, setting `Student.project_id`,
                                       auto-closing other student submissions) / Reject / Revision
  GET  /faculty/stats                → Department and assigned section statistics
"""

import json
import os
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from core.dependencies import get_current_user, get_current_user_flexible, require_faculty, verify_faculty_submission_access
from database import get_db
from core.config import settings
from services.similarity_service import (
    auto_reject_similar_pending_proposals,
    build_composite_text,
    check_department_similarity,
    generate_embedding,
    json_to_embedding,
    parse_details_json,
    sync_faiss_index,
)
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
from schemas import FacultyDecision, MessageResponse, ReviewOut, SubmissionOut
from routers.submissions import (
    format_approved_project_response,
    format_submission_response,
    format_under_review_response,
    get_fifo_queue_position,
)

router = APIRouter(prefix="/faculty", tags=["Faculty Dashboard"])

LOCK_EXPIRY_MINUTES = 15


def get_assigned_sections_list(faculty_member) -> List[str]:
    """Returns list of section names assigned to this faculty."""
    if not faculty_member or getattr(faculty_member, "role", "faculty") == "hod":
        return []
    if getattr(faculty_member, "permission_level", "department") == "department":
        return []
    assigned_raw = getattr(faculty_member, "assigned_sections", "") or ""
    return [s.strip().upper() for s in assigned_raw.split(",") if s.strip()]


def check_fifo_eligible(sub: UnderReviewProject, current_faculty: Faculty, db: Session) -> Optional[UnderReviewProject]:
    """
    Returns the earlier pending submission if `sub` is not at the front of the FIFO queue.
    If `sub` is indeed the front of the queue (Queue #1), returns None.
    Queue order: submission_date.asc(), review_project_id.asc().
    Applies strictly to AI-approved submissions (< 60% similarity) eligible for faculty review.
    """
    if sub.status == "rejected_by_ai":
        return None
    if sub.similarity_score is not None and round(sub.similarity_score * 100.0, 1) >= settings.SIMILARITY_REJECTION_THRESHOLD:
        return None
    if sub.status not in ("ai_approved", "waiting_review", "under_review"):
        return None

    query = db.query(UnderReviewProject).filter(
        UnderReviewProject.dept_id == sub.dept_id,
        UnderReviewProject.status.in_(["ai_approved", "waiting_review", "under_review"]),
        (UnderReviewProject.similarity_score == None) | (UnderReviewProject.similarity_score < (settings.SIMILARITY_REJECTION_THRESHOLD / 100.0)),
    )
    if getattr(current_faculty, "permission_level", "department") == "section":
        assigned_secs = get_assigned_sections_list(current_faculty)
        if assigned_secs:
            query = query.filter(UnderReviewProject.section.in_(assigned_secs))

    earliest = query.order_by(
        UnderReviewProject.submission_date.asc(),
        UnderReviewProject.review_project_id.asc(),
    ).first()

    if earliest and earliest.review_project_id != sub.review_project_id:
        return earliest
    return None


@router.get("/submissions", response_model=List[SubmissionOut])
def list_faculty_submissions(
    section_name: Optional[str] = Query(None, description="Filter by section (e.g. CSE-A)"),
    academic_year: Optional[str] = Query(None, description="Filter by academic year"),
    semester: Optional[str] = Query(None, description="Filter by semester"),
    status_filter: Optional[str] = Query(None, description="Filter by status ('fifo_queue', 'under_review', 'approved', 'rejected', 'revision')"),
    db: Session = Depends(get_db),
    current_faculty = Depends(require_faculty),
):
    """
    Retrieves project proposals for faculty review:
      - Department Isolation: strictly filtered by faculty's assigned department.
      - Section Isolation: section-level faculty can ONLY see proposals in assigned sections.
      - FIFO Sorting: Pending queue is strictly sorted by submission_date ASC, review_project_id ASC.
    """
    dept_id = current_faculty.dept_id
    assigned_secs = get_assigned_sections_list(current_faculty)

    # 1. If requesting approved projects, query `projects` table
    if status_filter == "approved":
        p_query = db.query(Project).filter(Project.dept_id == dept_id)
        if academic_year:
            p_query = p_query.filter(Project.academic_year == academic_year)
        if semester:
            p_query = p_query.filter(Project.semester == semester)
        if getattr(current_faculty, "permission_level", "department") == "section":
            p_query = p_query.filter(Project.section.in_(assigned_secs))
        elif section_name:
            p_query = p_query.filter(Project.section == section_name.strip())

        approved_projects = p_query.order_by(Project.approval_date.desc()).all()
        return [format_approved_project_response(p, db) for p in approved_projects]

    # 2. Otherwise query `under_review_projects` table
    query = db.query(UnderReviewProject).filter(UnderReviewProject.dept_id == dept_id)

    # Section restriction
    if getattr(current_faculty, "permission_level", "department") == "section":
        if not assigned_secs:
            return []
        if section_name:
            if section_name.strip().upper() not in assigned_secs:
                raise HTTPException(status_code=403, detail="You are not authorized to access this section.")
            query = query.filter(UnderReviewProject.section == section_name.strip())
        else:
            query = query.filter(UnderReviewProject.section.in_(assigned_secs))
    elif section_name:
        query = query.filter(UnderReviewProject.section == section_name.strip())

    if academic_year:
        query = query.filter(UnderReviewProject.academic_year == academic_year)
    if semester:
        query = query.filter(UnderReviewProject.semester == semester)

    if status_filter == "fifo_queue":
        # FIFO queue contains only AI-approved submissions (< 60% similarity) awaiting faculty review
        query = query.filter(
            UnderReviewProject.status.in_(["ai_approved", "waiting_review", "under_review"]),
            (UnderReviewProject.similarity_score == None) | (UnderReviewProject.similarity_score < (settings.SIMILARITY_REJECTION_THRESHOLD / 100.0)),
        )
        query = query.order_by(UnderReviewProject.submission_date.asc(), UnderReviewProject.review_project_id.asc())
    elif status_filter == "ai_approved":
        query = query.filter(
            UnderReviewProject.status.in_(["ai_approved", "waiting_review"]),
            (UnderReviewProject.similarity_score == None) | (UnderReviewProject.similarity_score < (settings.SIMILARITY_REJECTION_THRESHOLD / 100.0)),
        )
        query = query.order_by(UnderReviewProject.submission_date.asc(), UnderReviewProject.review_project_id.asc())
    elif status_filter == "rejected_by_ai":
        query = query.filter(UnderReviewProject.status == "rejected_by_ai")
        query = query.order_by(UnderReviewProject.submission_date.desc())
    elif status_filter in ("rejected", "rejected_by_faculty"):
        query = query.filter(UnderReviewProject.status.in_(["rejected", "rejected_by_faculty"]))
        query = query.order_by(UnderReviewProject.submission_date.desc())
    elif status_filter == "all":
        # Audit/history view of all submissions
        query = query.order_by(UnderReviewProject.submission_date.desc())
    elif status_filter:
        query = query.filter(UnderReviewProject.status == status_filter)
        query = query.order_by(UnderReviewProject.submission_date.desc())
    else:
        # Default view: Faculty sees and reviews ONLY AI-approved submissions with similarity < 60%!
        # AI-rejected submissions are stored for history, but NEVER shown as pending reviews.
        query = query.filter(
            UnderReviewProject.status.in_(["ai_approved", "waiting_review", "under_review"]),
            (UnderReviewProject.similarity_score == None) | (UnderReviewProject.similarity_score < (settings.SIMILARITY_REJECTION_THRESHOLD / 100.0)),
        )
        query = query.order_by(
            UnderReviewProject.submission_date.asc(),
            UnderReviewProject.review_project_id.asc(),
        )

    submissions = query.all()

    # Automatically clean expired locks (>15 minutes)
    now = datetime.utcnow()
    for s in submissions:
        if s.review_locked_at and (now - s.review_locked_at) > timedelta(minutes=LOCK_EXPIRY_MINUTES):
            s.review_locked_by = None
            s.review_locked_at = None
            if s.status == "under_review":
                s.status = "ai_approved"
    db.commit()

    return [format_under_review_response(s, db) for s in submissions]


@router.get("/submissions/{submission_id}")
def get_submission_detail_faculty(
    submission_id: int,
    db: Session = Depends(get_db),
    current_faculty = Depends(require_faculty),
):
    """
    Full proposal detail, student info, 9 structured key points, PDF path, and similarity report.
    Checks under_review_projects first, then projects table.
    """
    sub = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == submission_id).first()
    if sub:
        verify_faculty_submission_access(current_faculty, sub, db)
        student = db.query(Student).filter(Student.usn == sub.student_usn).first()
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
            "student": {
                "id": student.student_id if student else None,
                "name": student.name if student else (sub.student.name if sub.student else "Unknown"),
                "usn": sub.student_usn,
                "email": student.email if student else "N/A",
                "department": sub.department.department_name if sub.department else "N/A",
                "section": sub.section or "CSE-A",
                "academic_year": sub.academic_year or "2026-2027",
                "semester": sub.semester or "5",
            },
            "similarity_report": {
                "top_score": report.top_score if report else None,
                "top_score_percent": f"{report.top_score * 100:.1f}%" if report and report.top_score is not None else None,
                "verdict": report.verdict if report else None,
                "top_matches": matches,
                "llm_explanation": report.llm_explanation if report else None,
                "suggestions": report.suggestions if report else None,
            } if report else None,
            "existing_review": {
                "decision": review.decision if review else None,
                "comments": review.comments if review else None,
                "reviewed_at": review.reviewed_at if review else None,
                "faculty_name": review.faculty.name if review and review.faculty else None,
            },
        }

    # Check approved projects table
    proj = db.query(Project).filter(Project.project_id == submission_id).first()
    if proj:
        verify_faculty_submission_access(current_faculty, proj, db)
        student = db.query(Student).filter(Student.usn == proj.student_usn).first()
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
            "student": {
                "id": student.student_id if student else None,
                "name": student.name if student else "Unknown",
                "usn": proj.student_usn,
                "email": student.email if student else "N/A",
                "department": proj.department.department_name if proj.department else "N/A",
                "section": proj.section or "CSE-A",
                "academic_year": proj.academic_year or "2026-2027",
                "semester": proj.semester or "5",
            },
            "similarity_report": {
                "top_score": report.top_score if report else None,
                "top_score_percent": f"{report.top_score * 100:.1f}%" if report and report.top_score is not None else None,
                "verdict": report.verdict if report else None,
                "top_matches": matches,
                "llm_explanation": report.llm_explanation if report else None,
                "suggestions": report.suggestions if report else None,
            } if report else None,
            "existing_review": {
                "decision": review.decision if review else "approved",
                "comments": review.comments if review else "Approved project proposal.",
                "reviewed_at": review.reviewed_at if review else proj.approval_date,
                "faculty_name": review.faculty.name if review and review.faculty else None,
            },
        }

    raise HTTPException(status_code=404, detail="Proposal not found.")


@router.get("/submissions/{submission_id}/pdf")
def get_submission_synopsis_pdf(
    submission_id: int,
    db: Session = Depends(get_db),
    current_faculty = Depends(get_current_user_flexible),
):
    """
    Direct endpoint for faculty to view/download the uploaded synopsis PDF.
    Validates department/section authorization.
    """
    sub = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == submission_id).first()
    proj = None
    if not sub:
        proj = db.query(Project).filter(Project.project_id == submission_id).first()

    if not sub and not proj:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    verify_faculty_submission_access(current_faculty, sub or proj, db)

    pdf_path = sub.synopsis_pdf_path if sub else proj.synopsis_pdf_path
    if not pdf_path:
        raise HTTPException(status_code=404, detail="No synopsis PDF document was uploaded with this proposal.")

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
        raise HTTPException(status_code=404, detail=f"Synopsis PDF file '{filename}' was not found on server storage.")

    return FileResponse(
        path=resolved_path,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.post("/lock/{submission_id}", response_model=MessageResponse)
def lock_submission_for_review(
    submission_id: int,
    db: Session = Depends(get_db),
    current_faculty = Depends(require_faculty),
):
    """
    Prevents multiple faculty from reviewing the same project simultaneously.
    Sets status to 'under_review' and stores review_locked_by and timestamp.
    """
    sub = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")

    verify_faculty_submission_access(current_faculty, sub, db)

    if sub.status == "rejected_by_ai" or (sub.similarity_score is not None and round(sub.similarity_score * 100.0, 1) >= settings.SIMILARITY_REJECTION_THRESHOLD):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This project was automatically rejected by the AI system (similarity >= 60%) and cannot be locked or reviewed by faculty.",
        )

    # Enforce FIFO Review Order: earlier pending submission must be reviewed first
    earlier_sub = check_fifo_eligible(sub, current_faculty, db)
    if earlier_sub:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Proposals must be reviewed in FIFO order. Please review earlier submissions first (Queue #1: ID #{earlier_sub.review_project_id} - '{earlier_sub.project_title}').",
        )

    now = datetime.utcnow()
    # Check if currently locked by someone else and lock has not expired
    if (
        sub.review_locked_by
        and sub.review_locked_by != current_faculty.faculty_id
        and sub.review_locked_at
        and (now - sub.review_locked_at) < timedelta(minutes=LOCK_EXPIRY_MINUTES)
    ):
        locked_by_user = db.query(Faculty).filter(Faculty.faculty_id == sub.review_locked_by).first()
        reviewer_name = locked_by_user.name if locked_by_user else "Another faculty member"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This proposal is currently under review by {reviewer_name}. Please choose another proposal from the queue.",
        )

    # Acquire lock
    sub.review_locked_by = current_faculty.faculty_id
    sub.review_locked_at = now
    if sub.status in ("ai_approved", "submitted", "waiting_review"):
        sub.status = "under_review"
    db.commit()

    return {"message": "Proposal successfully locked for your review."}


@router.post("/unlock/{submission_id}", response_model=MessageResponse)
def unlock_submission_for_review(
    submission_id: int,
    db: Session = Depends(get_db),
    current_faculty = Depends(require_faculty),
):
    """
    Releases the concurrent review lock and reverts status to ai_approved if not decided.
    """
    sub = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")

    verify_faculty_submission_access(current_faculty, sub, db)

    sub.review_locked_by = None
    sub.review_locked_at = None
    if sub.status == "under_review":
        sub.status = "ai_approved"
    db.commit()

    return {"message": "Review lock released."}


@router.post("/review/{submission_id}", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
def submit_review_decision(
    submission_id: int,
    decision_data: FacultyDecision,
    db: Session = Depends(get_db),
    current_faculty = Depends(require_faculty),
):
    """
    Submits evaluation decision:
      - 'approved':
          Executes atomic database transaction:
          1. Inserts proposal into `projects` table (retaining all 9 structured key points).
          2. Updates corresponding student's `project_id` in `students` table.
          3. Transfers Embedding and SimilarityReport to the new `project_id`.
          4. Records FacultyReview referencing `project_id` and `faculty_id`.
          5. Removes proposal from `under_review_projects`.
          6. Auto-withdraws any other pending proposals from the same student.
      - 'rejected':
          Sets status to 'rejected_by_faculty', stores review history.
      - 'revision_requested':
          Sets status to 'revision'.
    """
    valid_decisions = ("approved", "rejected", "revision_requested")
    if decision_data.decision not in valid_decisions:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid decision. Must be one of: {', '.join(valid_decisions)}",
        )

    sub = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found in pending review queue.")

    verify_faculty_submission_access(current_faculty, sub, db)

    if sub.status == "rejected_by_ai" or (sub.similarity_score is not None and round(sub.similarity_score * 100.0, 1) >= settings.SIMILARITY_REJECTION_THRESHOLD):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This project was automatically rejected by the AI system (similarity >= 60%). It cannot be reviewed or approved by faculty.",
        )

    # Enforce FIFO Review Order: earlier pending submission must be reviewed first
    earlier_sub = check_fifo_eligible(sub, current_faculty, db)
    if earlier_sub:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Proposals must be reviewed in FIFO order. Please review earlier submissions first (Queue #1: ID #{earlier_sub.review_project_id} - '{earlier_sub.project_title}').",
        )

    # 1. Approval Workflow inside atomic database transaction
    if decision_data.decision == "approved":
        # RECHECK SIMILARITY against latest approved projects in `projects` table
        emb_row = db.query(Embedding).filter(Embedding.review_project_id == sub.review_project_id).first()
        if emb_row and emb_row.vector_json:
            sub_vector = json_to_embedding(emb_row.vector_json)
        else:
            comp_text = build_composite_text(sub.project_title, parse_details_json(sub.project_details))
            sub_vector = generate_embedding(comp_text)

        recheck_res = check_department_similarity(
            new_submission=sub,
            new_composite_embedding=sub_vector,
            db=db,
            top_k=5,
        )

        recheck_score_pct = round(recheck_res.top_score * 100.0, 1)
        rejection_threshold = settings.SIMILARITY_REJECTION_THRESHOLD

        if recheck_res.top_score >= (rejection_threshold / 100.0):
            # Auto-reject proposal due to similarity with a project approved earlier in queue
            sub.status = "rejected_by_ai"
            sub.rejection_type = "Project Already Taken"
            sub.rejection_timestamp = datetime.utcnow()
            sub.rejection_reason = "Project Already Taken – A similar project has already been approved for another student."
            sub.similarity_score = recheck_res.top_score
            sub.review_locked_by = None
            sub.review_locked_at = None
            if recheck_res.top_matches:
                sub.most_similar_project_id = recheck_res.top_matches[0].submission_id
                sub.most_similar_project_title = recheck_res.top_matches[0].title

            matches_json = json.dumps([m.model_dump() for m in recheck_res.top_matches])
            rep = db.query(SimilarityReport).filter(SimilarityReport.review_project_id == sub.review_project_id).first()
            if rep:
                rep.top_score = recheck_res.top_score
                rep.verdict = "rejected_by_ai"
                rep.top_matches_json = matches_json
            else:
                rep = SimilarityReport(
                    review_project_id=sub.review_project_id,
                    top_score=recheck_res.top_score,
                    verdict="rejected_by_ai",
                    top_matches_json=matches_json,
                )
                db.add(rep)

            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Approval blocked: Proposal is {recheck_score_pct:.1f}% similar to newly approved project '{sub.most_similar_project_title}'. Automatically rejected: Project Already Taken – A similar project has already been approved for another student.",
            )

        try:
            # Step 1: Insert into projects table
            new_project = Project(
                student_usn=sub.student_usn,
                project_title=sub.project_title,
                project_details=sub.project_details,
                dept_id=sub.dept_id,
                approval_date=datetime.utcnow(),
                academic_year=sub.academic_year,
                semester=sub.semester,
                section=sub.section,
                synopsis_pdf_path=sub.synopsis_pdf_path,
            )
            db.add(new_project)
            db.flush()  # Populates new_project.project_id

            # Step 2: Update student's approved project_id
            student = db.query(Student).filter(Student.usn == sub.student_usn).first()
            if student:
                student.project_id = new_project.project_id

            # Step 3: Transfer Embedding to approved project
            db.query(Embedding).filter(Embedding.review_project_id == sub.review_project_id).update({
                Embedding.project_id: new_project.project_id,
                Embedding.review_project_id: None,
            }, synchronize_session=False)

            # Step 4: Transfer SimilarityReport to approved project
            db.query(SimilarityReport).filter(SimilarityReport.review_project_id == sub.review_project_id).update({
                SimilarityReport.project_id: new_project.project_id,
                SimilarityReport.review_project_id: None,
            }, synchronize_session=False)

            # Step 5: Record FacultyReview history
            review = FacultyReview(
                project_id=new_project.project_id,
                review_project_id=None,
                faculty_id=current_faculty.faculty_id if hasattr(current_faculty, "faculty_id") else 1,
                decision="approved",
                comments=decision_data.comments,
                reviewed_at=datetime.utcnow(),
            )
            db.add(review)

            # Step 6: Auto-withdraw any other pending proposals from this student
            other_proposals = (
                db.query(UnderReviewProject)
                .filter(
                    UnderReviewProject.student_usn == sub.student_usn,
                    UnderReviewProject.review_project_id != sub.review_project_id,
                    UnderReviewProject.status.in_(["ai_approved", "submitted", "waiting_review", "under_review", "revision"]),
                )
                .all()
            )
            for other in other_proposals:
                other.status = "withdrawn"
                other.withdrawal_reason = (
                    f"Closed automatically: Student proposal '{sub.project_title}' was approved by Prof. {current_faculty.name}."
                )
                other.review_locked_by = None
                other.review_locked_at = None

            # Step 7: Delete the approved proposal from under_review_projects
            db.delete(sub)
            db.commit()
            db.refresh(review)

            # Step 8: Keep FAISS index synchronized with projects table
            sync_faiss_index(db, new_project.dept_id)

            # Step 9: Automatically sweep and reject any remaining pending proposals in the same department
            # that are >= 60% similar to the newly approved project ("Project Already Taken")
            auto_reject_similar_pending_proposals(db, new_project.dept_id, new_project)

            return ReviewOut(
                id=review.id,
                submission_id=new_project.project_id,
                faculty_id=review.faculty_id,
                faculty_name=current_faculty.name,
                decision=review.decision,
                comments=review.comments,
                reviewed_at=review.reviewed_at,
            )
        except Exception as e:
            db.rollback()
            raise HTTPException(status_code=500, detail=f"Failed to complete approval transaction: {str(e)}")

    elif decision_data.decision == "rejected":
        sub.status = "rejected_by_faculty"
        sub.rejection_type = "Faculty Rejection"
        sub.rejection_timestamp = datetime.utcnow()
        sub.rejection_reason = decision_data.comments or "Proposal rejected by faculty evaluation."
        sub.review_locked_by = None
        sub.review_locked_at = None

        db.query(FacultyReview).filter(FacultyReview.review_project_id == sub.review_project_id).delete()
        review = FacultyReview(
            review_project_id=sub.review_project_id,
            project_id=None,
            faculty_id=current_faculty.faculty_id if hasattr(current_faculty, "faculty_id") else 1,
            decision="rejected",
            comments=decision_data.comments,
            reviewed_at=datetime.utcnow(),
        )
        db.add(review)
        db.commit()
        db.refresh(review)

        return ReviewOut(
            id=review.id,
            submission_id=sub.review_project_id,
            faculty_id=review.faculty_id,
            faculty_name=current_faculty.name,
            decision=review.decision,
            comments=review.comments,
            reviewed_at=review.reviewed_at,
        )

    elif decision_data.decision == "revision_requested":
        sub.status = "revision"
        sub.review_locked_by = None
        sub.review_locked_at = None

        db.query(FacultyReview).filter(FacultyReview.review_project_id == sub.review_project_id).delete()
        review = FacultyReview(
            review_project_id=sub.review_project_id,
            project_id=None,
            faculty_id=current_faculty.faculty_id if hasattr(current_faculty, "faculty_id") else 1,
            decision="revision_requested",
            comments=decision_data.comments,
            reviewed_at=datetime.utcnow(),
        )
        db.add(review)
        db.commit()
        db.refresh(review)

        return ReviewOut(
            id=review.id,
            submission_id=sub.review_project_id,
            faculty_id=review.faculty_id,
            faculty_name=current_faculty.name,
            decision=review.decision,
            comments=review.comments,
            reviewed_at=review.reviewed_at,
        )


@router.get("/stats")
def get_faculty_dashboard_stats(
    db: Session = Depends(get_db),
    current_faculty = Depends(require_faculty),
):
    """
    Returns department and section statistics tailored to the faculty member's
    department and assigned sections.
    """
    dept_id = current_faculty.dept_id
    assigned_secs = get_assigned_sections_list(current_faculty)
    dept = db.query(Department).filter(Department.id == dept_id).first() if dept_id else None

    u_query = db.query(UnderReviewProject).filter(UnderReviewProject.dept_id == dept_id)
    p_query = db.query(Project).filter(Project.dept_id == dept_id)

    if getattr(current_faculty, "permission_level", "department") == "section":
        if assigned_secs:
            u_query = u_query.filter(UnderReviewProject.section.in_(assigned_secs))
            p_query = p_query.filter(Project.section.in_(assigned_secs))
        else:
            u_query = u_query.filter(UnderReviewProject.review_project_id == -1)
            p_query = p_query.filter(Project.project_id == -1)

    waiting = u_query.filter(UnderReviewProject.status.in_(["ai_approved", "submitted", "waiting_review"])).count()
    under_review = u_query.filter(UnderReviewProject.status == "under_review").count()
    rejected_ai = u_query.filter(UnderReviewProject.status == "rejected_by_ai").count()
    rejected_faculty = u_query.filter(UnderReviewProject.status.in_(["rejected", "rejected_by_faculty"])).count()
    rejected_total = rejected_ai + rejected_faculty
    revision = u_query.filter(UnderReviewProject.status == "revision").count()
    approved = p_query.count()
    total = waiting + under_review + approved + rejected_total + revision

    accessible_sections = []
    if dept:
        all_dept_sections = [s for s in dept.sections if s.is_active]
        if getattr(current_faculty, "permission_level", "department") == "section":
            accessible_sections = [
                {"id": s.id, "section_name": s.section_name}
                for s in all_dept_sections
                if s.section_name.upper() in assigned_secs
            ]
        else:
            accessible_sections = [
                {"id": s.id, "section_name": s.section_name}
                for s in all_dept_sections
            ]

    return {
        "department_id": dept.id if dept else None,
        "department_name": dept.department_name if dept else "N/A",
        "department_code": dept.department_code if dept else "ALL",
        "permission_level": getattr(current_faculty, "permission_level", "department"),
        "accessible_sections": accessible_sections,
        "total_submissions": total,
        "waiting_review": waiting,
        "ai_approved": waiting,
        "under_review": under_review,
        "approved": approved,
        "rejected": rejected_total,
        "rejected_by_ai": rejected_ai,
        "rejected_by_faculty": rejected_faculty,
        "revision_requested": revision,
    }
